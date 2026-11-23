#!/usr/bin/env python3
"""Download the raw Amazon Review Data (2018) files for Clothing, Shoes and Jewelry.

Source: McAuley Lab, UC San Diego (Ni, Li & McAuley, EMNLP 2019)
        https://cseweb.ucsd.edu/~jmcauley/datasets/amazon_v2/
Files:  product metadata (~1.57 GB) and the complete review file (~3.48 GB).

Run from the project folder:  python3 pipeline/download.py
Re-running resumes a partial download and skips files that are already complete.
Standard library only. If Python reports an SSL certificate error, use the
curl commands in the README instead.
"""
import sys
import urllib.request
from pathlib import Path

BASE = "https://mcauleylab.ucsd.edu/public_datasets/data/amazon_v2"
FILES = {
    "meta_Clothing_Shoes_and_Jewelry.json.gz": f"{BASE}/metaFiles2/meta_Clothing_Shoes_and_Jewelry.json.gz",
    "Clothing_Shoes_and_Jewelry.json.gz": f"{BASE}/categoryFiles/Clothing_Shoes_and_Jewelry.json.gz",
}
RAW = Path("data/raw")


def remote_size(url):
    with urllib.request.urlopen(urllib.request.Request(url, method="HEAD")) as resp:
        return int(resp.headers.get("Content-Length", 0))


def download(url, dest):
    size = remote_size(url)
    have = dest.stat().st_size if dest.exists() else 0
    if size and have == size:
        print(f"  already complete: {dest} ({size / 1e9:.2f} GB)")
        return
    req = urllib.request.Request(url, headers={"Range": f"bytes={have}-"} if have else {})
    print(f"  {'resuming' if have else 'downloading'} {dest.name} ({size / 1e9:.2f} GB)")
    with urllib.request.urlopen(req) as resp, open(dest, "ab" if have else "wb") as out:
        if have and resp.status != 206:          # server ignored the Range header: start over
            out.seek(0)
            out.truncate()
            have = 0
        done = have
        while True:
            chunk = resp.read(1 << 20)
            if not chunk:
                break
            out.write(chunk)
            done += len(chunk)
            if size:
                sys.stderr.write(f"\r  {done / 1e9:.2f} / {size / 1e9:.2f} GB ({100 * done / size:.0f}%)")
    sys.stderr.write("\n")
    if size and dest.stat().st_size != size:
        sys.exit(f"{dest.name} is incomplete; run the script again to resume.")


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    for name, url in FILES.items():
        download(url, RAW / name)
    print("Done. Next: python3 pipeline/check_dataset.py  (optional)  or  python3 pipeline/build_subset.py")


if __name__ == "__main__":
    main()
