#!/usr/bin/env python3
"""Hand labels for Tailor: export the shared sample to CSVs, then load filled CSVs as "human" runs.

    python3 pipeline/labels.py export --names Ana_G Ninjin Ana_I        # writes labels_<name>.csv
    python3 pipeline/labels.py load labels_Ninjin.csv --labeler Ninjin   # one human run per labeler

The 200 reviews are the first 200 of the same seeded sample extract.py uses, so every
LLM run with --n 200 or more covers them and can be compared label by label.
Loaded labels go through the same validation trigger as LLM output.
"""

import argparse
import csv
import json
import sys
from collections import OrderedDict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from extract import connect, load_env, sample_reviews  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
GUIDE = ROOT / "report" / "labeling_guide.md"
COLUMNS = ["review_id", "title", "body", "aspect", "sentiment", "evidence", "issue", "issue_evidence"]


# Creates one blank spreadsheet (CSV) per team member, splitting the sample
# reviews between them so each person labels their own share by hand.
def export(args):
    with connect() as conn:
        reviews = sample_reviews(conn, args.n, args.seed)
    if len(reviews) < args.n:
        raise SystemExit(f"Only {len(reviews)} eligible reviews found.")
    share = -(-len(reviews) // len(args.names))  # ceiling division
    for k, name in enumerate(args.names):
        path = ROOT / f"labels_{name}.csv"
        with path.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(COLUMNS)
            for review_id, title, body in reviews[k * share:(k + 1) * share]:
                w.writerow([review_id, title, body, "", "", "", "", ""])
        print(f"{path.name}: {min(share, len(reviews) - k * share)} reviews")
    print("These files hold review text: share them with the team, but don't commit them.")


# Reads a filled-in spreadsheet and saves those hand labels to the database,
# so they can be compared with the AI's answers. Prints any rows that were rejected.
def load(args):
    reviews = OrderedDict()  # review_id -> {aspect -> aspect dict}
    with open(args.file, newline="", encoding="utf-8-sig") as f:
        for line_no, row in enumerate(csv.DictReader(f), start=2):
            try:
                review_id = int(row["review_id"])
            except (KeyError, ValueError):
                raise SystemExit(f"Line {line_no}: missing or bad review_id.")
            aspects = reviews.setdefault(review_id, OrderedDict())
            aspect = (row.get("aspect") or "").strip().lower()
            if not aspect:
                continue  # review discusses none of the aspects
            try:
                sentiment = int(float((row.get("sentiment") or "").strip()))
            except ValueError:
                sentiment = row.get("sentiment")  # left as-is; the trigger quarantines it
            entry = aspects.setdefault(aspect, {"aspect": aspect, "sentiment": sentiment,
                                                "evidence": (row.get("evidence") or "").strip(), "issues": []})
            issue = (row.get("issue") or "").strip().lower()
            if issue:
                entry["issues"].append({"issue": issue,
                                        "evidence": (row.get("issue_evidence") or row.get("evidence") or "").strip()})

    guide = GUIDE.read_text() if GUIDE.exists() else "labeling guide v1"
    with connect() as conn:
        run_id = conn.execute(
            """INSERT INTO extraction_run (source, prompt_version, instructions, labeler, finished_at)
               VALUES ('human', %s, %s, %s, now()) RETURNING run_id""",
            (args.guide_version, guide, args.labeler)).fetchone()[0]
        for review_id, aspects in reviews.items():
            conn.execute("INSERT INTO extraction (run_id, review_id, raw) VALUES (%s, %s, %s)",
                         (run_id, review_id, json.dumps({"aspects": list(aspects.values())})))
        bad = conn.execute("SELECT reason, detail, review_id FROM quarantine WHERE run_id = %s ORDER BY review_id",
                           (run_id,)).fetchall()
    print(f"Run {run_id} ({args.labeler}): {len(reviews)} reviews loaded, {len({b[2] for b in bad})} quarantined.")
    for reason, detail, review_id in bad:
        print(f"  review {review_id}: {reason} ({detail})")
    if bad:
        print("Fix those rows in the CSV, delete this run, then load the file again:\n"
              f"  DELETE FROM extraction WHERE run_id = {run_id}; DELETE FROM extraction_run WHERE run_id = {run_id};")


# Main program: reads the command ("export" or "load") and runs the matching step.
def main():
    load_env()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("export", help="write one CSV per labeler")
    e.add_argument("--names", nargs="+", required=True)
    e.add_argument("--n", type=int, default=200)
    e.add_argument("--seed", default="tailor")
    l_ = sub.add_parser("load", help="load one filled CSV as a human run")
    l_.add_argument("file")
    l_.add_argument("--labeler", required=True)
    l_.add_argument("--guide-version", default="guide-v1")
    args = ap.parse_args()
    export(args) if args.cmd == "export" else load(args)


if __name__ == "__main__":
    main()
