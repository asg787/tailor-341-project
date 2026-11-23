#!/usr/bin/env python3
"""Record or verify SHA-256 checksums of the raw and cleaned data files.

The data itself is not in git, but this small manifest is. It proves that
everyone is working on byte-identical data (important: hand labels refer to
review_id values, which only match if the cleaned CSVs match).

Run from the project folder:
    python3 pipeline/checksums.py --write    # after downloading / rebuilding (data owner)
    python3 pipeline/checksums.py            # verify your copy matches the manifest
"""
import argparse
import hashlib
import sys
from pathlib import Path

MANIFEST = Path("data/checksums.sha256")
FILES = [
    "data/raw/meta_Clothing_Shoes_and_Jewelry.json.gz",
    "data/raw/Clothing_Shoes_and_Jewelry.json.gz",
    "data/clean/brand_group.csv",
    "data/clean/brand.csv",
    "data/clean/category.csv",
    "data/clean/product.csv",
    "data/clean/size.csv",
    "data/clean/color.csv",
    "data/clean/review.csv",
]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--write", action="store_true", help="rewrite the manifest from the files on disk")
    args = ap.parse_args()

    if args.write:
        lines = [f"{sha256(f)}  {f}" for f in FILES if Path(f).exists()]
        MANIFEST.write_text("\n".join(lines) + "\n")
        print(f"Wrote {len(lines)} checksums to {MANIFEST}")
        return

    if not MANIFEST.exists():
        sys.exit(f"No {MANIFEST} yet. The data owner creates it with --write.")
    ok = True
    for line in MANIFEST.read_text().splitlines():
        digest, path = line.split(maxsplit=1)
        if not Path(path).exists():
            print(f"  skip      {path} (not on this machine)")
            continue
        match = sha256(path) == digest
        ok &= match
        print(f"  {'OK      ' if match else 'MISMATCH'}  {path}")
    sys.exit(0 if ok else "Some files differ from the manifest: re-download or rebuild them.")


if __name__ == "__main__":
    main()
