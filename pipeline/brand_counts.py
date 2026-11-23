#!/usr/bin/env python3
"""List the top clothing brands (2014-2018) so we can pick competing brand groups.

Run from the project folder:  python3 pipeline/brand_counts.py
Takes about 10 minutes. Saves the table to report/brand_counts.txt.
"""
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone

from check_dataset import brand_key, clean_brand, is_clothing, read_lines, ASIN_RE

RAW = "data/raw"

# 1. Clothing products -> (brand, subcategory)
product = {}
name = {}
for line in read_lines(f"{RAW}/meta_Clothing_Shoes_and_Jewelry.json.gz", "products"):
    p = json.loads(line)
    cat = p.get("category") or []
    key = brand_key(p.get("brand"))
    if is_clothing(cat) and key:
        product[p["asin"]] = (key, cat[3] if len(cat) > 3 else "Other")
        name.setdefault(key, clean_brand(p["brand"]))

# 2. Count 2014-2018 reviews per brand
reviews, stars, low = Counter(), Counter(), Counter()
subcats = defaultdict(Counter)
for line in read_lines(f"{RAW}/Clothing_Shoes_and_Jewelry.json.gz", "reviews"):
    m = ASIN_RE.search(line)
    if not m or m.group(1) not in product:
        continue
    r = json.loads(line)
    if not 2014 <= datetime.fromtimestamp(r["unixReviewTime"], tz=timezone.utc).year <= 2018:
        continue
    key, sub = product[r["asin"]]
    reviews[key] += 1
    stars[key] += r["overall"]
    low[key] += r["overall"] <= 2
    subcats[key][sub] += 1

# 3. Print the top 100 brands
lines = ["reviews | avg stars | 1-2 star % | brand | main subcategory"]
for key, n in reviews.most_common(100):
    top_sub, top_n = subcats[key].most_common(1)[0]
    lines.append(f"{n:>7,} | {stars[key] / n:.2f} | {100 * low[key] / n:4.1f}% | {name[key]} | {top_sub} ({100 * top_n // n}%)")
print("\n".join(lines))
with open("report/brand_counts.txt", "w") as f:
    f.write("\n".join(lines) + "\n")
