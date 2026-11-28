# Tailor

**Your reviews, measured.** CSDS 341 Final Project, Fall 2026.

## Why Tailor

A marketing manager sees a 3.8★ average and learns nothing they can act on. Is the fabric thin? Do the photos
make navy look black? Does the XL run small? Are half the five-star reviews fake? The answers are buried in
thousands of reviews nobody has time to read.

Tailor reads every review and turns it into checked answers to the three decisions marketing makes every week:
**what to fix, what to say, and what to trust.** For example: *"Your XL runs small"*, *"'Color differs from
photo' is rising for navy"*, *"Without its suspicious reviews, this product rates lower."* Every answer links
to the review quotes behind it.

Like a tailor, it measures, finds where something doesn't fit, and fixes it:

| Step | What Tailor does |
|---|---|
| **Measure** | Extracts what customers say about fit, quality, color, material and more |
| **Fit** | Finds what's wrong and where: by size, color, product and brand |
| **Alter** | Ranks what to fix first: rating drivers and emerging issues |
| **Check the seams** | Flags reviews that look fake, so decisions rest on genuine feedback |

## How it works

PostgreSQL is the core of the system:

1. **Structure.** An LLM extracts facts from each review (aspect, sentiment, issue, evidence quote) into normalized tables.
2. **Validation.** Constraints and a trigger reject any AI output that uses an unknown issue, puts an issue under the wrong aspect, or quotes text that isn't in the review. Rejected output goes to a quarantine table, never to the dashboard.
3. **Provenance.** Every fact records the model, prompt version and run that produced it.
4. **Trust.** SQL rules flag likely fake reviews (copied text, rating bursts, bot-like reviewers).

The aspect and issue lists are stored as data, not code, so any brand can plug in its own reviews and categories.

## Data

[Amazon Review Data (2018)](https://cseweb.ucsd.edu/~jmcauley/datasets/amazon_v2/), McAuley Lab, UC San Diego,
category *Clothing, Shoes and Jewelry*. Distributed for academic research; please cite
Ni, Li & McAuley, *Justifying Recommendations Using Distantly-Labeled Reviews and Fine-Grained Aspects*, EMNLP 2019.

| | Rows |
|---|---:|
| Brand groups / brands | 3 / 17 |
| Categories | 224 |
| Products | 19,087 |
| Reviews (Jan 2014 – Oct 2018) | 300,669 |

Brand groups: **Activewear & Outdoor** (Columbia, Under Armour, The North Face, adidas, Nike),
**Women's Fast Fashion** (Allegra K, Zeagoo, MUXXN, Forever, G2 Chic, ACEFAST INC),
**Basics & Intimates** (Hanes, Warner's, David Archy, Duofold, Flexees, ExOfficio).

Where the data lives:

- **Raw files (~5 GB):** not stored here; `pipeline/download.py` fetches them from the official source.
- **Cleaned CSVs (~25 MB zipped):** attached to this repo's [Releases](../../releases) as `tailor_clean_data.zip`.
- **Fingerprints:** `data/checksums.sha256` (in git) proves everyone's copy is identical.
- **Every cleaning step and its row count:** `report/cleaning_log.md`.

## Requirements

- PostgreSQL 15 or newer, **or** Docker (see the Docker option below)
- Python 3.9 or newer (the data pipeline uses only the standard library)
- About 6 GB free disk space only if you rebuild from the raw data

## Setup

### 1. Get the cleaned data

**Option A (fast, recommended):** download `tailor_clean_data.zip` from the latest [Release](../../releases),
then from the project folder:

```bash
unzip tailor_clean_data.zip -d data/
python3 pipeline/checksums.py     # clean CSVs should say OK; raw files say "skip"
```

**Option B (rebuild from raw):**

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

### 2. Create and load the database

Run from the project folder. With [Postgres.app](https://postgresapp.com) no extra options are needed.
With the EnterpriseDB installer, add `-U postgres` to each command (or run `export PGUSER=postgres` once).

```bash
createdb tailor
psql -d tailor -f sql/01_schema.sql
psql -d tailor -f sql/02_seed_lookups.sql
psql -d tailor -f sql/10_load.sql
psql -d tailor -f sql/11_checks.sql
```

The load runs in one transaction (all or nothing) and takes a few seconds.
To start over: `dropdb tailor`, then repeat this step.

**Option: Docker (no local PostgreSQL needed).** `docker compose up -d` starts PostgreSQL 16 with the project
folder mounted, then run the same scripts inside the container:

```bash
docker compose up -d
docker compose exec db psql -U tailor -d tailor -f sql/01_schema.sql
docker compose exec db psql -U tailor -d tailor -f sql/02_seed_lookups.sql
docker compose exec db psql -U tailor -d tailor -f sql/10_load.sql
docker compose exec db psql -U tailor -d tailor -f sql/11_checks.sql
```

Connect other tools to `localhost:5434`, database `tailor`, user and password `tailor`.

### 3. Dashboard

### 3. Apply the physical design

After loading the database, apply the selected index
and materialized view:

```bash
psql -d tailor -f sql/20_physical_design.sql
```

For Docker:

```bash
docker compose exec db psql -U tailor -d tailor -f sql/20_physical_design.sql
```

These optimizations were selected based on query
performance, storage requirements, and insertion overhead.

### 4. Run the dashboard

From the project root, create a Python virtual environment
and install the dashboard dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r app/requirements.txt
```

Create a local environment configuration:

```bash
cp .env.example .env
```

Update the PostgreSQL connection settings in `.env`
to match your local database. For Docker, use port 5434.

Launch the dashboard:

```bash
streamlit run app/dashboard.py
```

Open http://localhost:8501 in your browser.

The dashboard provides interactive visualizations of
brand performance, customer satisfaction, rating trends,
product attributes, and database performance.

### 5. Physical design evaluation

The physical design experiments compare baseline query
performance against alternative composite indexes,
a partial covering index, and a materialized view.

The product-level index experiments were repeated five
times, with median execution times used for comparison.

| Index configuration | Median execution time | Speedup |
|---|---:|---:|
| Baseline | 14.460 ms | 1.00x |
| ASIN-first composite | 0.185 ms | 78.16x |
| Date-first composite | 2.096 ms | 6.90x |
| Partial covering index | 0.134 ms | 107.91x |

The partial covering index was selected for product-level
review retrieval. A materialized view was selected for
frequently accessed brand-level summaries.

The experimental scripts, execution plans, storage
measurements, and insertion overhead results are available
in `eval/`.

See [Physical Design Evaluation](eval/physical_design_summary.md)
for the full results and trade-offs.

## Repo layout

| Path | What it is |
|---|---|
| `pipeline/download.py` | Downloads the two raw 2018 files into `data/raw/` |
| `pipeline/check_dataset.py` | Profiles the raw files (brand, price, size/color coverage); output in `report/dataset_check.md` |
| `pipeline/brand_counts.py` | Lists the top clothing brands, used to choose the brand groups |
| `pipeline/build_subset.py` | Filters and cleans the data, writes one CSV per table and the cleaning log |
| `pipeline/checksums.py` | Writes / verifies `data/checksums.sha256` so everyone has identical data |
| `sql/01_schema.sql` | Tables, keys, constraints and functional dependencies |
| `sql/02_seed_lookups.sql` | Aspect and issue codes the LLM may use |
| `sql/10_load.sql` | Bulk-loads the CSVs in one transaction |
| `sql/11_checks.sql` | Row counts and data-quality checks |
| `report/` | Report sections, ER diagram source, dataset check, brand candidates, cleaning log |
| `docker-compose.yml` | Optional PostgreSQL 16 in Docker |
| `data/raw/`, `data/clean/` | Data files (not committed) |
| `sql/workload.sql` | Analytical SQL queries for customer satisfaction and brand trends |
| `sql/20_physical_design.sql` | Selected index and materialized view |
| `app/` | Interactive Streamlit dashboard and database connectivity |
| `eval/` | Physical design experiments, execution plans, and performance results |

## Working together

Branches, pull requests, the pre-commit safety hook, secrets and data versioning are described in
[CONTRIBUTING.md](CONTRIBUTING.md). First step after cloning: `git config core.hooksPath .githooks`.

## Team

- Person 1: dataset, data pipeline, core schema, ER diagram, README
- Person 2: LLM extraction pipeline, provenance, validation trigger
- Person 3: workload queries, physical design experiments, dashboard
