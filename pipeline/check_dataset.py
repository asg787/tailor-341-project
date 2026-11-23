#!/usr/bin/env python3
"""Check that the Amazon Review Data (2018) clothing files support our project.

Reads the two raw files straight from their .gz form (nothing is unzipped to
disk) and prints the numbers we need to confirm the dataset and fill in
Section 2 of the report. Standard library only, Python 3.9+.

Usage (from the project folder):
    python3 pipeline/check_dataset.py
    python3 pipeline/check_dataset.py --since 2012 --top-brands 40

Expect roughly 10-20 minutes: the review file holds 32 million reviews.
Results are printed and also saved to report/dataset_check.md.
"""
import argparse
import gzip
import json
import re
import sys
import zlib
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ASIN_RE = re.compile(r'"asin": "([^"]+)"')
PRICE_RE = re.compile(r"^\$\s?(\d{1,5}(?:,\d{3})*(?:\.\d{1,2})?)$")
SAMPLE_MOD = 20  # duplicate checks use a 1-in-20 hash sample to keep memory small


def clean_brand(raw):
    """'  by Levi\'s ' -> "Levi's"; returns '' when there is no usable brand."""
    if not isinstance(raw, str):
        return ""
    b = re.sub(r"<[^>]+>", " ", raw)
    b = re.sub(r"\s+", " ", b).strip()
    b = re.sub(r"^by\s+", "", b, flags=re.IGNORECASE)
    return "" if b.lower() in {"", "unknown", "n/a", "na", "none", "generic", "unbranded"} else b


def brand_key(raw):
    """Grouping key: spellings that differ only in case or spacing merge."""
    return clean_brand(raw).lower()


def parse_price(raw):
    if isinstance(raw, (int, float)):
        return float(raw) if raw > 0 else None
    if not isinstance(raw, str):
        return None
    m = PRICE_RE.match(raw.strip())
    return float(m.group(1).replace(",", "")) if m else None


def is_clothing(cat):
    """Women's or Men's clothing: Clothing, Shoes & Jewelry > Women|Men > Clothing > ..."""
    return (isinstance(cat, list) and len(cat) >= 3
            and cat[1] in ("Women", "Men") and cat[2] == "Clothing")


def read_lines(path, label):
    """Yield text lines from a .gz file; stop cleanly if the file is cut short."""
    n = 0
    try:
        with gzip.open(path, "rt", encoding="utf-8", errors="replace") as f:
            for line in f:
                n += 1
                if n % 2_000_000 == 0:
                    sys.stderr.write(f"  {label}: {n:,} lines\n")
                yield line
    except (EOFError, zlib.error, OSError) as e:
        sys.stderr.write(f"  {label}: stopped early after {n:,} lines ({e.__class__.__name__}); "
                         "the download may be incomplete\n")


def pct(a, b):
    return f"{100 * a / b:.1f}%" if b else "n/a"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--raw-dir", default="data/raw")
    ap.add_argument("--since", type=int, default=2012, help="first review year to count (default 2012)")
    ap.add_argument("--top-brands", type=int, default=40)
    ap.add_argument("--out", default="report/dataset_check.md")
    args = ap.parse_args()

    raw = Path(args.raw_dir)
    meta_path = raw / "meta_Clothing_Shoes_and_Jewelry.json.gz"
    rev_path = raw / "Clothing_Shoes_and_Jewelry.json.gz"
    for p in (meta_path, rev_path):
        if not p.exists():
            sys.exit(f"Missing {p}. Download it first (see README / chat instructions).")

    out = []
    def say(line=""):
        print(line)
        out.append(line)

    # ---------------------------------------------------------------- products
    print("Reading product metadata ...", file=sys.stderr)
    products = malformed_meta = dup_asin = 0
    top_paths = Counter()
    clothing_brand = {}          # asin -> brand key (clothing products only)
    clothing_by_dept = Counter()
    clothing_no_brand = clothing_price = 0
    brand_spelling = defaultdict(Counter)
    seen_asin = set()
    for line in read_lines(meta_path, "metadata"):
        try:
            p = json.loads(line)
        except json.JSONDecodeError:
            malformed_meta += 1
            continue
        products += 1
        asin = p.get("asin")
        if asin in seen_asin:
            dup_asin += 1
            continue
        seen_asin.add(asin)
        cat = p.get("category") or []
        top_paths[" > ".join(cat[:3])] += 1
        if not is_clothing(cat):
            continue
        clothing_by_dept[cat[1]] += 1
        key = brand_key(p.get("brand"))
        if not key:
            clothing_no_brand += 1
            continue
        clothing_brand[asin] = key
        brand_spelling[key][clean_brand(p["brand"])] += 1
        if parse_price(p.get("price")) is not None:
            clothing_price += 1
    seen_asin = None
    clothing_products = sum(clothing_by_dept.values())

    # ----------------------------------------------------------------- reviews
    print("Reading reviews ...", file=sys.stderr)
    reviews = malformed_rev = 0
    c_reviews = c_window = 0
    per_year = Counter()
    per_brand = Counter()          # reviews in the time window, per brand
    style_any = style_size = style_color = verified = has_vote = has_image = empty_text = 0
    style_keys = Counter()
    rating_dist = Counter()
    # duplicate checks on hash samples
    variant_seen, variant_copies, variant_sampled = set(), 0, 0
    text_first_reviewer, text_multi, text_sampled = {}, set(), 0
    for line in read_lines(rev_path, "reviews"):
        reviews += 1
        m = ASIN_RE.search(line)
        if not m or m.group(1) not in clothing_brand:
            continue                       # fast skip: not a clothing product we kept
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            malformed_rev += 1
            continue
        c_reviews += 1
        try:
            year = datetime.fromtimestamp(int(r["unixReviewTime"]), tz=timezone.utc).year
        except (KeyError, TypeError, ValueError, OverflowError, OSError):
            continue
        per_year[year] += 1
        if year < args.since:
            continue
        c_window += 1
        per_brand[clothing_brand[r["asin"]]] += 1
        rating_dist[int(r.get("overall") or 0)] += 1
        text = (r.get("reviewText") or "").strip()
        if not text:
            empty_text += 1
        style = r.get("style") or {}
        if style:
            style_any += 1
            style_keys.update(style.keys())
            keys = " ".join(style.keys()).lower()
            style_size += "size" in keys
            style_color += "color" in keys
        verified += bool(r.get("verified"))
        has_vote += bool(r.get("vote"))
        has_image += bool(r.get("image"))
        reviewer = r.get("reviewerID", "")
        # Amazon copies: same reviewer + same day + same text under different products
        if hash(reviewer) % SAMPLE_MOD == 0:
            variant_sampled += 1
            k = hash((reviewer, r.get("unixReviewTime"), text))
            if k in variant_seen:
                variant_copies += 1
            else:
                variant_seen.add(k)
        # Fake-review signal: the same non-trivial text from different reviewers
        if len(text) >= 40:
            th = hash(text)
            if th % SAMPLE_MOD == 0:
                text_sampled += 1
                first = text_first_reviewer.setdefault(th, reviewer)
                if first != reviewer:
                    text_multi.add(th)

    # ----------------------------------------------------------------- report
    ranked = per_brand.most_common()
    top = ranked[: args.top_brands]
    top_total = sum(n for _, n in top)
    big_brands = sum(1 for _, n in ranked if n >= 2000)
    name = lambda k: brand_spelling[k].most_common(1)[0][0]

    say("# Dataset check: Amazon Review Data (2018), Clothing, Shoes and Jewelry")
    say()
    say(f"Run on {datetime.now():%Y-%m-%d %H:%M}. Reviews counted from {args.since} on.")
    say()
    say("## Products")
    say(f"- Products in metadata file: {products:,} (malformed lines skipped: {malformed_meta:,}; duplicate asin records: {dup_asin:,})")
    say(f"- Women's + Men's clothing products: {clothing_products:,} ({', '.join(f'{d}: {n:,}' for d, n in clothing_by_dept.items())})")
    say(f"- Clothing products with a usable brand: {len(clothing_brand):,} ({pct(len(clothing_brand), clothing_products)}); no brand: {clothing_no_brand:,}")
    say(f"- Branded clothing products with a numeric price: {clothing_price:,} ({pct(clothing_price, len(clothing_brand))})")
    say("- Most common category paths (first 3 levels), to confirm the clothing filter:")
    for path, n in top_paths.most_common(15):
        say(f"    {n:>9,}  {path}")
    say()
    say("## Reviews")
    say(f"- Reviews in file: {reviews:,} (malformed: {malformed_rev:,})")
    say(f"- Reviews of branded Women's/Men's clothing (all years): {c_reviews:,}")
    say(f"- ... from {args.since} on: {c_window:,}")
    say("- Reviews per year: " + ", ".join(f"{y}: {n:,}" for y, n in sorted(per_year.items()) if y >= 2008))
    say(f"- Star ratings ({args.since}+): " + ", ".join(f"{s}*: {pct(n, c_window)}" for s, n in sorted(rating_dist.items())))
    say(f"- With size/color info (style): {pct(style_any, c_window)}  | size: {pct(style_size, c_window)}  | color: {pct(style_color, c_window)}")
    say("- Most common style keys: " + ", ".join(f"{k!r} {n:,}" for k, n in style_keys.most_common(8)))
    say(f"- Verified purchase: {pct(verified, c_window)}  | has helpful votes: {pct(has_vote, c_window)}  | has customer photo: {pct(has_image, c_window)}  | empty text: {pct(empty_text, c_window)}")
    say()
    say("## Duplicates (estimated from a 1-in-20 hash sample)")
    say(f"- Amazon variant copies (same reviewer, day and text under another product): {pct(variant_copies, variant_sampled)} of sampled reviews")
    say(f"- Identical text (40+ chars) posted by different reviewers: {len(text_multi):,} distinct texts in a sample of {text_sampled:,} reviews")
    say()
    say(f"## Brands ({args.since}+)")
    say(f"- Brands with at least 2,000 clothing reviews: {big_brands}")
    say(f"- Top {len(top)} brands hold {top_total:,} reviews:")
    for k, n in top:
        say(f"    {n:>9,}  {name(k)}")
    say()
    say("## Is this the right dataset?")
    checks = [
        (f"At least 30 brands with 2,000+ clothing reviews ({big_brands})", big_brands >= 30),
        (f"Price on at least 30% of branded clothing products ({pct(clothing_price, len(clothing_brand))})",
         len(clothing_brand) and clothing_price / len(clothing_brand) >= 0.30),
        (f"Size/color on at least 70% of clothing reviews ({pct(style_any, c_window)})",
         c_window and style_any / c_window >= 0.70),
        (f"At least 100,000 reviews in the top {len(top)} brands ({top_total:,})", top_total >= 100_000),
        (f"Some identical texts from different reviewers, for the trust checks ({len(text_multi):,})", len(text_multi) > 0),
    ]
    for text, ok in checks:
        say(f"- [{'PASS' if ok else 'FAIL'}] {text}")

    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"\nSaved to {args.out}", file=sys.stderr)


if __name__ == "__main__":
    main()
