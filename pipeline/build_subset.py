#!/usr/bin/env python3
"""Build the cleaned Tailor subset from the raw Amazon Review Data (2018) files.

Keeps Women's and Men's clothing from 17 brands in 3 competing groups,
reviews from 2014-2018, and writes one CSV per table to data/clean/ plus a
cleaning log (report/cleaning_log.md) with the row count of every step.

Run from the project folder:   python3 pipeline/build_subset.py
Standard library only. Takes about 10 minutes. Deterministic: the same raw
files always give the same rows and the same review_id values.
"""
import csv
import hashlib
import html
import json
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from check_dataset import ASIN_RE, brand_key, clean_brand, is_clothing, parse_price, read_lines

RAW = Path("data/raw")
OUT = Path("data/clean")
LOG = Path("report/cleaning_log.md")
FIRST_YEAR, LAST_YEAR = 2014, 2018

# Brand groups chosen from report/brand_candidates.txt (keys are lower-case brand names).
GROUPS = {
    "Activewear & Outdoor": ["columbia", "under armour", "the north face", "adidas", "nike"],
    "Women's Fast Fashion": ["allegra k", "zeagoo", "muxxn", "forever", "g2 chic", "acefast inc"],
    "Basics & Intimates": ["hanes", "warner's", "david archy", "duofold", "flexees", "exofficio"],
}
BRAND_GROUP = {b: g for g, brands in GROUPS.items() for b in brands}

# Size labels are kept as bought ("L (US 14)", "Medium / US 10", "36C") in the size lookup
# table, which adds a standard letter size so fit analysis can group them.
SIZE_MAP = {
    "xx-small": "XXS", "xxs": "XXS", "x-small": "XS", "xs": "XS", "small": "S", "s": "S",
    "medium": "M", "m": "M", "large": "L", "l": "L", "x-large": "XL", "xl": "XL",
    "xx-large": "XXL", "xxl": "XXL", "2xl": "XXL", "xxx-large": "3XL", "xxxl": "3XL", "3xl": "3XL",
    "4x-large": "4XL", "xxxx-large": "4XL", "4xl": "4XL", "5x-large": "5XL", "5xl": "5XL",
    "one size": "One Size", "one-size": "One Size", "os": "One Size",
}
SIZE_SPLIT = re.compile(r"\s*[(/=,]\s*|\s+-\s+")      # "L (US 14)" -> "L", "XXL = 18-20" -> "XXL"
BRA_SIZE = re.compile(r"^\d{2}(AA|A|B|C|DDD|DD|D|E|F|G|H)$", re.I)
NUMERIC_SIZE = re.compile(r"^\d{1,2}(\.\d)?$|^\d{2}W?\s*x\s*\d{2}L?$", re.I)

# Color names map to a family by keyword ("Tnf Black" -> black, "Navy Blue" -> navy).
COLOR_FAMILIES = [
    ("navy", r"navy"), ("black", r"black|ebony|onyx|jet"), ("white", r"white|ivory|cream|snow"),
    ("grey", r"gr[ae]y|charcoal|heather|silver|slate|ash"), ("blue", r"blue|denim|indigo|teal|aqua|turquoise|sky"),
    ("red", r"red|burgundy|wine|maroon|crimson|scarlet"), ("pink", r"pink|rose|blush|fuchsia|magenta|coral"),
    ("purple", r"purple|violet|lavender|plum|lilac"), ("green", r"green|olive|mint|sage|army|khaki green"),
    ("yellow", r"yellow|mustard|gold|lemon"), ("orange", r"orange|rust|peach|apricot"),
    ("brown", r"brown|khaki|tan|camel|coffee|chocolate|mocha|cognac"), ("beige", r"beige|nude|taupe|sand|almond|latte|skin"),
    ("multi", r"assorted|multi|print|plaid|floral|stripe|leopard|camo|pattern|tartan"),
]
COLOR_RE = [(fam, re.compile(rf"\b({pat})", re.I)) for fam, pat in COLOR_FAMILIES]

MAX_CATEGORY_DEPTH = 5   # Clothing, Shoes & Jewelry > Women > Clothing > Lingerie, Sleep & Lounge > Lingerie
MATERIAL_WORDS = re.compile(r"polyester|cotton|spandex|elastane|rayon|nylon|wool|leather|viscose|modal|acrylic|lycra", re.I)
SMALL_WORDS = {"and", "&", "for", "of", "the", "with", "to", "in", "on", "or"}
CODE_IN_TITLE = re.compile(r"\bvar |function\s*\(|window\.|\{|\}")
SHIPPING_BULLET = re.compile(r"^(package dimensions|product dimensions|shipping weight|asin|item model number|"
                             r"date first|domestic shipping|international shipping|upc|department|"
                             r"amazon best sellers rank|average customer review)", re.I)


def clean_text(t):
    if not isinstance(t, str):
        return ""
    t = html.unescape(t)
    t = re.sub(r"<br\s*/?>", "\n", t, flags=re.I)
    t = re.sub(r"<[^>]+>", "", t)
    t = re.sub(r"[ \t]+", " ", t)
    return t.strip()


def is_category_name(part):
    """Real Amazon category names are short, Title Case words ("Tops, Tees & Blouses").
    Amazon sometimes appends product text instead: "Elastane,Polyester",
    "Detachable faux fur on fixed hood", "68% Cotton", "Slim Fit,Autumn Cropped Denim Pants."."""
    if not part or len(part) > 40 or re.search(r"[:()%\d]|,\S|\.$", part) or MATERIAL_WORDS.search(part):
        return False
    words = re.findall(r"[^\s,]+", part)
    return all(w[0].isupper() or w.lower() in SMALL_WORDS for w in words)


def clean_category(cat, counts):
    """Keep the breadcrumb up to the first entry that is not a real category, max 5 levels."""
    path = []
    for part in cat[:MAX_CATEGORY_DEPTH]:
        part = clean_text(part)
        if not is_category_name(part):
            counts["products: category path cut at a non-category entry"] += 1
            break
        path.append(part)
    return path


def clean_features(raw, counts):
    """Listing bullet points as a JSON array: HTML, shipping details and oversized bullets removed, max 12."""
    if not isinstance(raw, list):
        return "[]"
    bullets = []
    for b in raw:
        b = clean_text(b) if isinstance(b, str) else ""
        if not b or len(b) > 500 or CODE_IN_TITLE.search(b):
            continue
        if SHIPPING_BULLET.search(b):
            counts["products: shipping-detail bullet points removed"] += 1
            continue
        bullets.append(b)
    return json.dumps(bullets[:12], ensure_ascii=False)


def style_fields(style):
    size = color = None
    for k, v in (style or {}).items():
        k, v = k.strip().rstrip(":").lower(), clean_text(v)
        if not v:
            continue
        if k.startswith("size"):
            size = v[:40]
        elif k.startswith("color"):
            color = v[:60]
    return size, color


def size_info(label):
    """(standard letter size or None, size system) for a size label as bought."""
    head = SIZE_SPLIT.split(label.strip(), maxsplit=1)[0].strip().lower()
    std = SIZE_MAP.get(head) or SIZE_MAP.get(label.strip().lower())
    if std:
        return std, "one size" if std == "One Size" else "letter"
    if BRA_SIZE.match(label.strip()):
        return None, "bra"
    if NUMERIC_SIZE.match(head) or NUMERIC_SIZE.match(label.strip()):
        return None, "numeric"
    return None, "other"


def color_family(label):
    families = {fam for fam, rx in COLOR_RE if rx.search(label)}
    if families == {"navy", "blue"}:
        return "navy"
    if len(families) == 1:
        return families.pop()
    return "multi" if len(families) > 1 else "other"


def main():
    for f in ("meta_Clothing_Shoes_and_Jewelry.json.gz", "Clothing_Shoes_and_Jewelry.json.gz"):
        if not (RAW / f).exists():
            sys.exit(f"Missing {RAW / f}. Download it first.")
    OUT.mkdir(parents=True, exist_ok=True)
    counts = Counter()

    # ---- brand groups and brands (ids follow the order in GROUPS) ----------
    group_id = {g: i for i, g in enumerate(GROUPS, 1)}
    brand_id = {b: i for i, b in enumerate(BRAND_GROUP, 1)}
    brand_name = {}

    # ---- products ----------------------------------------------------------
    print("Pass 1/2: products", file=sys.stderr)
    category_id = {}          # tuple(path) -> id; parents always get an id before children
    category_rows = []
    product_rows = []
    kept = {}                 # asin -> brand key
    seen = set()
    for line in read_lines(RAW / "meta_Clothing_Shoes_and_Jewelry.json.gz", "products"):
        try:
            p = json.loads(line)
        except json.JSONDecodeError:
            counts["products: malformed lines skipped"] += 1
            continue
        counts["products: read"] += 1
        cat = p.get("category") or []
        key = brand_key(p.get("brand"))
        if not is_clothing(cat) or key not in BRAND_GROUP:
            continue
        asin = p.get("asin")
        if asin in seen:
            counts["products: duplicate asin records dropped"] += 1
            continue
        seen.add(asin)
        counts["products: Women's/Men's clothing of the 17 brands"] += 1
        title = clean_text(p.get("title"))
        if not title:
            counts["products: dropped, no title"] += 1
            continue
        if len(title) > 300 or CODE_IN_TITLE.search(title):
            counts["products: dropped, title is leftover web-page code"] += 1
            continue
        path = clean_category(cat, counts)
        for depth in range(1, len(path) + 1):
            node = tuple(path[:depth])
            if node not in category_id:
                category_id[node] = len(category_id) + 1
                parent = category_id.get(node[:-1]) if depth > 1 else None
                category_rows.append([category_id[node], "" if parent is None else parent, node[-1], depth])
        price = parse_price(p.get("price"))
        counts["products: kept with a price"] += price is not None
        brand_name.setdefault(key, clean_brand(p["brand"]))
        features = clean_features(p.get("feature"), counts)
        counts["products: kept with listing bullet points"] += features != "[]"
        product_rows.append([asin, brand_id[key], category_id[tuple(path)], title,
                             "" if price is None else f"{price:.2f}", features])
        kept[asin] = key
    counts["products: kept"] = len(product_rows)

    # ---- reviews -----------------------------------------------------------
    print("Pass 2/2: reviews", file=sys.stderr)
    review_rows = []
    copies_seen, natural_key_seen = set(), set()
    per_brand, per_year = Counter(), Counter()
    for line in read_lines(RAW / "Clothing_Shoes_and_Jewelry.json.gz", "reviews"):
        m = ASIN_RE.search(line)
        if not m or m.group(1) not in kept:
            continue
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            counts["reviews: malformed lines skipped"] += 1
            continue
        counts["reviews: of kept products (all years)"] += 1
        try:
            day = datetime.fromtimestamp(int(r["unixReviewTime"]), tz=timezone.utc).date()
        except (KeyError, TypeError, ValueError, OverflowError, OSError):
            counts["reviews: dropped, bad date"] += 1
            continue
        if not FIRST_YEAR <= day.year <= LAST_YEAR:
            counts[f"reviews: dropped, outside {FIRST_YEAR}-{LAST_YEAR}"] += 1
            continue
        rating = r.get("overall")
        if rating not in (1.0, 2.0, 3.0, 4.0, 5.0):
            counts["reviews: dropped, invalid rating"] += 1
            continue
        body = clean_text(r.get("reviewText"))
        if not body:
            counts["reviews: dropped, empty text"] += 1
            continue
        reviewer = r.get("reviewerID") or ""
        if not reviewer:
            counts["reviews: dropped, no reviewer"] += 1
            continue
        asin = r["asin"]
        # Amazon shows one review on every variant: same reviewer, day and text -> keep one copy.
        copy_key = hashlib.md5(f"{reviewer}|{day}|{body}".encode()).digest()
        if copy_key in copies_seen:
            counts["reviews: dropped, Amazon variant copy"] += 1
            continue
        copies_seen.add(copy_key)
        if (reviewer, asin, day) in natural_key_seen:
            counts["reviews: dropped, second review same reviewer/product/day"] += 1
            continue
        natural_key_seen.add((reviewer, asin, day))
        size, color = style_fields(r.get("style"))
        try:
            votes = int(str(r.get("vote") or "0").replace(",", ""))
        except ValueError:
            votes = 0
        review_rows.append([len(review_rows) + 1, asin, reviewer, int(rating), clean_text(r.get("summary")), body,
                            day.isoformat(), "true" if r.get("verified") else "false", max(votes, 0),
                            size or "", color or "", "true" if r.get("image") else "false"])
        per_brand[kept[asin]] += 1
        per_year[day.year] += 1
    counts["reviews: kept"] = len(review_rows)

    # ---- write CSVs ----------------------------------------------------------
    def write(name, header, rows):
        with open(OUT / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(header)
            w.writerows(rows)

    write("brand_group", ["group_id", "name"], [[i, g] for g, i in group_id.items()])
    write("brand", ["brand_id", "name", "name_key", "group_id"],
          [[i, brand_name.get(b, b), b, group_id[BRAND_GROUP[b]]] for b, i in brand_id.items()])
    write("category", ["category_id", "parent_id", "name", "depth"], category_rows)
    write("product", ["asin", "brand_id", "category_id", "title", "price_usd", "features"], product_rows)
    sizes = sorted({r[9] for r in review_rows if r[9]})
    colors = sorted({r[10] for r in review_rows if r[10]})
    size_rows = [[s, *size_info(s)] for s in sizes]
    write("size", ["size_label", "standard_size", "size_system"], [[s, std or "", sys_] for s, std, sys_ in size_rows])
    write("color", ["color_label", "color_family"], [[c, color_family(c)] for c in colors])
    write("review", ["review_id", "asin", "reviewer_id", "rating", "title", "body", "reviewed_on",
                     "verified", "helpful_votes", "size_label", "color_label", "has_photo"], review_rows)

    # ---- cleaning log ----------------------------------------------------------
    n = len(review_rows) or 1
    with_size = sum(1 for r in review_rows if r[9])
    with_color = sum(1 for r in review_rows if r[10])
    lines = ["# Cleaning log", "", f"Generated by pipeline/build_subset.py on {datetime.now():%Y-%m-%d %H:%M}.",
             f"Scope: Women's and Men's clothing, {len(brand_id)} brands in {len(group_id)} groups, reviews {FIRST_YEAR}-{LAST_YEAR}.",
             "", "## Row counts", "", "| Step | Rows |", "|---|---:|"]
    lines += [f"| {k} | {v:,} |" for k, v in counts.items()]
    std_of = {s: std for s, std, _ in size_rows}
    fam_of = {c: color_family(c) for c in colors}
    with_std = sum(1 for r in review_rows if r[9] and std_of[r[9]])
    with_fam = sum(1 for r in review_rows if r[10] and fam_of[r[10]] != "other")
    lines += ["", f"Categories: {len(category_rows):,}. Reviews with size: {100 * with_size / n:.1f}%, with color: {100 * with_color / n:.1f}%.",
              f"Size labels: {len(sizes):,} distinct; {100 * with_std / n:.1f}% of reviews map to a standard letter size.",
              f"Color labels: {len(colors):,} distinct; {100 * with_fam / n:.1f}% of reviews map to a named color family.",
              "", "## Reviews per brand", "", "| Group | Brand | Reviews |", "|---|---|---:|"]
    for g, brands in GROUPS.items():
        lines += [f"| {g} | {brand_name.get(b, b)} | {per_brand[b]:,} |" for b in brands]
    lines += ["", "## Reviews per year", "", "| Year | Reviews |", "|---:|---:|"]
    lines += [f"| {y} | {c:,} |" for y, c in sorted(per_year.items())]
    LOG.parent.mkdir(parents=True, exist_ok=True)
    LOG.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nKept {len(product_rows):,} products and {len(review_rows):,} reviews. CSVs in {OUT}/, log in {LOG}.")


if __name__ == "__main__":
    main()
