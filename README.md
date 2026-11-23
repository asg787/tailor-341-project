# Tailor

**Your reviews, measured.** CSDS 341 Final Project, Fall 2026.

Tailor turns customer reviews into checked answers to the three decisions marketing makes every week:
what to fix, what to say, and what to trust. An LLM reads each review and extracts structured facts
(aspect, sentiment, issue, evidence quote). PostgreSQL validates every fact, records which model and
prompt produced it, flags suspicious reviews, and serves a marketing dashboard where every answer links
back to the quotes behind it. Demo data: Amazon clothing reviews, 17 brands in 3 competing groups.

| Step | What Tailor does |
|---|---|
| **Measure** | Extracts what customers say about fit, quality, color, material and more |
| **Fit** | Finds what's wrong and where: by size, color, product and brand |
| **Alter** | Ranks what to fix first: rating drivers and emerging issues |
| **Check the seams** | Flags reviews that look fake, so decisions rest on genuine feedback |

## Data

[Amazon Review Data (2018)](https://cseweb.ucsd.edu/~jmcauley/datasets/amazon_v2/), McAuley Lab, UC San Diego,
category *Clothing, Shoes and Jewelry*. Distributed for academic research; please cite
Ni, Li & McAuley, *Justifying Recommendations Using Distantly-Labeled Reviews and Fine-Grained Aspects*, EMNLP 2019.
Raw files are not stored in this repo; the scripts download them.

| | Rows |
|---|---:|
| Brand groups / brands | 3 / 17 |
| Categories | 351 |
| Products | 19,087 |
| Reviews (Jan 2014 – Oct 2018) | 300,669 |

Brand groups: **Activewear & Outdoor** (Columbia, Under Armour, The North Face, adidas, Nike),
**Women's Fast Fashion** (Allegra K, Zeagoo, MUXXN, Forever, G2 Chic, ACEFAST INC),
**Basics & Intimates** (Hanes, Warner's, David Archy, Duofold, Flexees, ExOfficio).
See `report/cleaning_log.md` for every cleaning step and its row count.

## Requirements

- PostgreSQL 15 or newer
- Python 3.9 or newer (the data pipeline uses only the standard library)
- About 6 GB free disk space if you rebuild from the raw data

## Setup

### Option A: use the shared cleaned data (fast, recommended for teammates)

1. Download `tailor_clean_data.zip` from the team's shared drive and unzip it so the CSVs are in `data/clean/`.
2. Check your copy is identical to everyone else's: `python3 pipeline/checksums.py`
3. Create the database and load it (step 3 below).

### Option B: rebuild everything from the raw data

```bash
python3 pipeline/download.py        # ~5 GB, resumes if interrupted
python3 pipeline/build_subset.py    # ~10 min: writes data/clean/*.csv and report/cleaning_log.md
```

If `download.py` reports an SSL error, download the two files with curl instead:

```bash
mkdir -p data/raw && cd data/raw
curl -L -C - -O https://mcauleylab.ucsd.edu/public_datasets/data/amazon_v2/metaFiles2/meta_Clothing_Shoes_and_Jewelry.json.gz
curl -L -C - -O https://mcauleylab.ucsd.edu/public_datasets/data/amazon_v2/categoryFiles/Clothing_Shoes_and_Jewelry.json.gz
cd ../..
```

The build is deterministic: everyone gets the same rows and the same `review_id`s.

### 3. Create and load the database

Run from the project folder. With a default macOS PostgreSQL install, add `-U postgres` to each command
(or run `export PGUSER=postgres` once).

```bash
createdb tailor
psql -d tailor -f sql/01_schema.sql
psql -d tailor -f sql/02_seed_lookups.sql
psql -d tailor -f sql/10_load.sql
psql -d tailor -f sql/11_checks.sql
```

The load runs in one transaction (all or nothing) and takes a few seconds.
To start over: `dropdb tailor`, then repeat step 3.

## Repo layout

| Path | What it is |
|---|---|
| `pipeline/download.py` | Downloads the two raw 2018 files into `data/raw/` |
| `pipeline/check_dataset.py` | Profiles the raw files (brand, price, size/color coverage); output in `report/dataset_check.md` |
| `pipeline/brand_counts.py` | Lists the top clothing brands, used to choose the brand groups |
| `pipeline/build_subset.py` | Filters and cleans the data, writes one CSV per table and the cleaning log |
| `pipeline/checksums.py` | Writes / verifies `data/checksums.sha256` so everyone has identical data |
| `sql/01_schema.sql` | Tables, keys and constraints |
| `sql/02_seed_lookups.sql` | Aspect and issue codes the LLM may use |
| `sql/10_load.sql` | Bulk-loads the CSVs in one transaction |
| `sql/11_checks.sql` | Row counts and data-quality checks |
| `report/` | Report sections, dataset check, brand candidates, cleaning log |
| `data/raw/`, `data/clean/` | Data files (not committed) |
| `app/` | Streamlit dashboard (to come) |
| `eval/` | Evaluation scripts and results (to come) |

## Working together

Branches, pull requests, the pre-commit safety hook, secrets and data versioning are described in
[CONTRIBUTING.md](CONTRIBUTING.md). First step after cloning: `git config core.hooksPath .githooks`.

## Team

- Person 1: dataset, data pipeline, core schema, README
- Person 2: LLM extraction pipeline, provenance, validation trigger
- Person 3: workload queries, physical design experiments, dashboard
