# Tailor

**Your reviews, measured.** CSDS 341 Final Project, Fall 2026.

## Why Tailor

A marketing manager sees a 3.8★ average and learns nothing they can act on. Is the fabric thin? Do the photos
make navy look black? Does the XL run small? Are half the five-star reviews fake? The answers are buried in
thousands of reviews nobody has time to read.

Tailor reads every review and turns it into checked answers to the three decisions marketing makes every week:
**what to fix, what to say, and what to trust.** For example: *"Your XL runs small"*, *"'Color differs from
photo' is rising for navy"*. Every answer links to the review quotes behind it.

Like a tailor, it measures, finds where something doesn't fit, and fixes it:

| Step | What Tailor does |
|---|---|
| **Measure** | Extracts what customers say about fit, quality, color, material and more |
| **Fit** | Finds what's wrong and where: by size, color, product and brand |
| **Alter** | Ranks what to fix first: rating drivers and emerging issues |
| **Check the seams** | Rejects AI output that can't be verified, and measures the AI against hand labels |

## How it works

PostgreSQL is the core of the system:

1. **Structure.** An LLM extracts facts from each review (aspect, sentiment, issue, evidence quote) into normalized tables.
2. **Validation.** Constraints and a trigger reject any AI output that uses an unknown aspect or issue, puts an issue under the wrong aspect, has a bad sentiment value, or quotes text that isn't in the review. Rejected output goes to a quarantine table with the reason, never to the dashboard. Each review's facts are saved all together or not at all.
3. **Provenance.** Every fact records the run that produced it, and every run records its model, prompt version and full prompt text.
4. **Evaluation.** 200 hand-labeled reviews are stored as "human" runs through the same trigger, so any LLM run can be scored against them in SQL.

The aspect and issue lists are stored as data, not code, so any brand can plug in its own reviews and categories.

## LLM results

All runs use `openai/gpt-oss-120b` on Groq's free tier, scored against the same 200 hand-labeled reviews.

| Run | Prompt | Reviews | Quarantined | Aspect F1 | Sentiment correct | Issue F1 |
|---|---|---:|---:|---:|---:|---:|
| 7 | v1 | 1,000 | 5.6% | 0.76 | 88% | 0.59 |
| 16 | v2 (stricter) | 200 | 5.0% | 0.77 | 90% | 0.56 |

Prompt v2 fixed color over-tagging (color F1 0.75 → 0.88) but barely moved the overall score, and issue
precision fell (0.60 → 0.53). Run 7 is the dataset the dashboard uses. Runs 13–15 are the hand labels.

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
- **Hand labels:** `labels/labels_1.csv` to `labels_3.csv` (in git), 200 reviews.
- **LLM results:** `llm_results.sql`, a data-only dump of the extraction tables, shared within the team
  (not in git). See step 3.

## Requirements

- PostgreSQL 15 or newer (e.g. [Postgres.app](https://postgresapp.com)), **or** Docker
- Python 3.9 or newer. Data preparation uses only the standard library; the LLM extraction and the
  dashboard need the packages in `requirements.txt` and `app/requirements.txt`
- A free [Groq](https://console.groq.com) API key, only if you run the LLM extraction yourself
- About 6 GB free disk space, only if you rebuild the data from the raw files

## Setup

### 0. Choose your database setup and create `.env`

Every script reads its database connection from a `.env` file in the project folder, so each person can
use whichever setup they have. There is no shared port: set yours once here.

```bash
cp .env.example .env
```

| | Docker (default in `.env.example`) | Postgres.app (local install) |
|---|---|---|
| Start it | `docker compose up -d` | open Postgres.app |
| `PGPORT` | `5434` | `5432` (or the port shown in Postgres.app) |
| `PGUSER` | `tailor` | your macOS username (run `whoami`) |
| `PGPASSWORD` | `tailor` | leave empty |
| Run a SQL file | `docker compose exec db psql -U tailor -d tailor -f <file>` | `psql -d tailor -f <file>` |

`PGHOST=localhost` and `PGDATABASE=tailor` stay the same in both. Add `GROQ_API_KEY` only if you
will run the LLM extraction (step 3). Never commit `.env`; git ignores it.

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

Run these from the project folder, in this order.

**Postgres.app:**

```bash
createdb tailor
psql -d tailor -f sql/01_schema.sql              # catalog and review tables
psql -d tailor -f sql/02_seed_lookups.sql        # aspect and issue codes
psql -d tailor -f sql/03_extraction_schema.sql   # extraction tables and validation trigger
psql -d tailor -f sql/10_load.sql                # bulk load (one transaction)
psql -d tailor -f sql/11_checks.sql              # row counts and data-quality checks
psql -d tailor -f sql/20_physical_design.sql     # selected index and materialized view
```

**Docker** (the container creates the `tailor` database itself):

```bash
docker compose up -d
docker compose exec db psql -U tailor -d tailor -f sql/01_schema.sql
docker compose exec db psql -U tailor -d tailor -f sql/02_seed_lookups.sql
docker compose exec db psql -U tailor -d tailor -f sql/03_extraction_schema.sql
docker compose exec db psql -U tailor -d tailor -f sql/10_load.sql
docker compose exec db psql -U tailor -d tailor -f sql/11_checks.sql
docker compose exec db psql -U tailor -d tailor -f sql/20_physical_design.sql
```

The load takes a few seconds. To start over: `dropdb tailor` (Postgres.app) or `docker compose down -v`
(Docker), then repeat this step. The physical-design choices are explained in step 6.

### 3. Get the LLM results

**Option A (fast, no API key): load our results.** Ask the team for `llm_results.sql`, put it in the
project folder, then:

```bash
docker compose exec -T db psql -U tailor -d tailor < llm_results.sql    # Postgres.app: psql -d tailor -f llm_results.sql
```

To replace older results first: `TRUNCATE extraction_run CASCADE;`. To share yours:

```bash
docker compose exec -T db pg_dump -U tailor -d tailor --data-only --disable-triggers \
  -t extraction_run -t extraction -t review_aspect -t review_issue -t quarantine > llm_results.sql
```

**Option B: run the extraction yourself.** It sends a seeded, balanced sample of reviews (20+ words,
no synthetic reviews, balanced by brand and rating) to `openai/gpt-oss-120b` on
[Groq](https://console.groq.com), and stores each raw answer in `extraction`. The validation trigger
then moves valid facts into `review_aspect` and `review_issue` and rejected output into `quarantine`.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python3 pipeline/extract.py --fake --n 20                  # test run, no API key needed
python3 pipeline/extract.py --prompt-version v1 --n 200    # real run (needs GROQ_API_KEY in .env)
python3 pipeline/extract.py --run-id 7 --n 1000            # resume or extend an existing run
python3 pipeline/extract.py --prompt-version v2 --n 200    # new run with the stricter prompt
```

The sample is the same every time, and `--n 200` is always the first 200 reviews of `--n 1000`, so
every run covers the hand-labeled reviews. The free tier is rate-limited (about 8,000 tokens per minute
plus a daily cap), so the script sends 8 reviews per request, splits requests that are too large, waits
and retries on rate limits, and can always be resumed with `--run-id`. Expect 1,000 reviews to take
several hours. Prompts are in `pipeline/prompts/`; each run records its model and prompt version.
The script also supports OpenRouter, Cerebras, Gemini and Claude through `LLM_PROVIDER` in `.env`.

### 4. Hand labels and accuracy

The 200 hand labels are in `labels/` and follow [report/labeling_guide.md](report/labeling_guide.md).
`llm_results.sql` already contains them. To load them yourself, or to make new label files:

```bash
python3 pipeline/labels.py load labels/labels_1.csv --labeler Ninjin   # one "human" run per file
python3 pipeline/labels.py export --names A B C                        # blank files for the same 200 reviews
```

A file with problems loads with the bad reviews listed as quarantined; fix those rows, delete the run
(the command is printed), and load it again.

Score any LLM run against the hand labels (per-aspect precision, recall and F1, sentiment accuracy,
issue F1, and the quarantine rate of every run):

```bash
docker compose exec -T db psql -U tailor -d tailor -v llm_run=7 < eval/accuracy.sql    # Postgres.app: psql -d tailor -v llm_run=7 -f eval/accuracy.sql
```

### 5. Run the dashboard

```bash
python3 -m venv .venv                 # skip if you created it in step 3
source .venv/bin/activate
pip install -r app/requirements.txt
streamlit run app/dashboard.py
```

Open http://localhost:8501. The dashboard connects with the settings in `.env` (step 0) and shows brand
performance, customer satisfaction, rating trends, product attributes and database performance.

### 6. Physical design evaluation

The physical design experiments compare baseline query performance against alternative composite
indexes, a partial covering index, and a materialized view. The product-level index experiments were
repeated five times, with median execution times used for comparison.

| Index configuration | Median execution time | Speedup |
|---|---:|---:|
| Baseline | 14.460 ms | 1.00x |
| ASIN-first composite | 0.185 ms | 78.16x |
| Date-first composite | 2.096 ms | 6.90x |
| Partial covering index | 0.134 ms | 107.91x |

The partial covering index was selected for product-level review retrieval, and a materialized view
for frequently accessed brand-level summaries. The scripts, execution plans, storage measurements and
insertion overhead results are in `eval/`; see [Physical Design Evaluation](eval/physical_design_summary.md)
for the full results and trade-offs.

## Repo layout

| Path | What it is |
|---|---|
| `pipeline/download.py` | Downloads the two raw 2018 files into `data/raw/` |
| `pipeline/check_dataset.py` | Profiles the raw files (brand, price, size/color coverage); output in `report/dataset_check.md` |
| `pipeline/brand_counts.py` | Lists the top clothing brands, used to choose the brand groups |
| `pipeline/build_subset.py` | Filters and cleans the data, writes one CSV per table and the cleaning log |
| `pipeline/checksums.py` | Writes / verifies `data/checksums.sha256` so everyone has identical data |
| `pipeline/extract.py` | LLM extraction: seeded sample, batching, retries, resume, `--fake` test mode |
| `pipeline/prompts/` | Prompt versions `v1.txt` and `v2.txt` |
| `pipeline/labels.py` | Exports blank hand-label files and loads filled ones as "human" runs |
| `sql/01_schema.sql` | Tables, keys, constraints and functional dependencies |
| `sql/02_seed_lookups.sql` | Aspect and issue codes the LLM may use |
| `sql/03_extraction_schema.sql` | Extraction and provenance tables and the validation trigger |
| `sql/10_load.sql` | Bulk-loads the CSVs in one transaction |
| `sql/11_checks.sql` | Row counts and data-quality checks |
| `sql/20_physical_design.sql` | Selected index and materialized view |
| `sql/workload.sql` | Analytical SQL queries for customer satisfaction and brand trends |
| `labels/` | The 200 hand-labeled reviews (evaluation reference set) |
| `eval/accuracy.sql` | Scores an LLM run against the hand labels |
| `eval/` | Also: physical design experiments, execution plans and performance results |
| `report/` | Report sections, ER diagram source, labeling guide, dataset check, brand candidates, cleaning log |
| `app/` | Interactive Streamlit dashboard and database connectivity |
| `docker-compose.yml` | Optional PostgreSQL 16 in Docker |
| `data/raw/`, `data/clean/` | Data files (not committed) |

## Working together

Branches, pull requests, the pre-commit safety hook, secrets and data versioning are described in
[CONTRIBUTING.md](CONTRIBUTING.md). First step after cloning: `git config core.hooksPath .githooks`.

## Team

- Ana Gomez: dataset, data cleaning, data pipeline, core schema, ER diagram
- Ninjin Bilgee: LLM extraction pipeline, prompts, validation trigger and quarantine, provenance, hand labels and accuracy evaluation
- Ana Izma: SQL workload design, query optimization, indexing and materialized views, performance benchmarking, interactive Streamlit dashboard, LLM results integration
