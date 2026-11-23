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

# Standard letter sizes; anything else is kept as cleaned text (e.g. "32W x 30L", "10").
SIZE_MAP = {
    "xx-small": "XXS", "xxs": "XXS", "x-small": "XS", "xs": "XS", "small": "S", "s": "S",
    "medium": "M", "m": "M", "large": "L", "l": "L", "x-large": "XL", "xl": "XL",
    "xx-large": "XXL", "xxl": "XXL", "2x": "XXL", "xxx-large": "3XL", "xxxl": "3XL", "3x": "3XL",
    "4x-large": "4XL", "xxxx-large": "4XL", "4x": "4XL", "5x-large": "5XL", "5x": "5XL",
}
JUNK_CATEGORY = re.compile(r"[:()%]|\d{2,}")   # breadcrumb entries that are really product text
MAX_CATEGORY_DEPTH = 5   # Clothing, Shoes & Jewelry > Women > Clothing > Lingerie, Sleep & Lounge > Lingerie
CODE_IN_TITLE = re.compile(r"\bvar |function\s*\(|window\.|\{|\}")


def clean_text(t):
    if not isinstance(t, str):
        return ""
    t = html.unescape(t)
    t = re.sub(r"<br\s*/?>", "\n", t, flags=re.I)
    t = re.sub(r"<[^>]+>", "", t)
    t = re.sub(r"[ \t]+", " ", t)
    return t.strip()


def clean_category(cat, counts):
    """Keep the breadcrumb up to the first entry that is really product text.

    Amazon appends feature text ("68% Cotton/28% Polyester", "cotton") after the
    real breadcrumb, so we stop at the first entry that is long, lower-case or
    contains digits/punctuation, and never go deeper than MAX_CATEGORY_DEPTH.
    """
    path = []
    for part in cat[:MAX_CATEGORY_DEPTH]:
        part = clean_text(part)
        if not part or len(part) > 40 or part[0].islower() or JUNK_CATEGORY.search(part):
            counts["products: category path cut at a junk entry"] += 1
            break
        path.append(part)
    return path


def clean_features(raw):
    """Listing bullet points as a JSON array: HTML removed, empty/oversized bullets dropped, max 12."""
    if not isinstance(raw, list):
        return "[]"
    bullets = [clean_text(b) for b in raw if isinstance(b, str)]
    bullets = [b for b in bullets if b and len(b) <= 500 and not CODE_IN_TITLE.search(b)]
    return json.dumps(bullets[:12], ensure_ascii=False)


def style_fields(style):
    size = color = None
    for k, v in (style or {}).items():
        k, v = k.strip().rstrip(":").lower(), clean_text(v)
        if not v:
            continue
        if k.startswith("size"):
            size = SIZE_MAP.get(v.lower(), v)[:40]
        elif k.startswith("color"):
            color = v[:60]
    return size, color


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
        features = clean_features(p.get("feature"))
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
    lines += ["", f"Categories: {len(category_rows):,}. Reviews with size: {100 * with_size / n:.1f}%, with color: {100 * with_color / n:.1f}%.",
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
