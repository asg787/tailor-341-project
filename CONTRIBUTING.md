# How we work

## One-time setup (each teammate)

```bash
git clone https://github.com/asg787/tailor-341-project.git
cd tailor-341-project
git config core.hooksPath .githooks     # turn on the safety checks
cp .env.example .env                    # add your own API key / database settings
```

Then get the data (README, step 1, Option A) and check it matches everyone else's:

```bash
python3 pipeline/checksums.py
```

## Daily workflow

**Never commit straight to `main`.** Each person works on their own branch:

| Person | Branch | Owns |
|---|---|---|
| Person 1 | `database-foundation` | dataset, pipeline, schema, ER diagram, README |
| Person 2 | `llm-pipeline` | LLM extraction, provenance, validation trigger, data quality |
| Person 3 | `queries-dashboard` | workload queries, indexes and performance, dashboard |

1. **Start of each work session:** bring your branch up to date with `main`, so you build on everyone's merged work:
   ```bash
   git switch <your-branch>
   git pull origin main
   ```
2. **Commit small and often**, with a message that says what changed and why:
   `sql: add composite index on review(asin, reviewed_on) for brand trend query`
3. **Push your branch** and open a pull request into `main` whenever a piece works (at least every day or two, so branches never drift far apart):
   ```bash
   git push origin <your-branch>
   ```
4. **One teammate reviews** and merges the pull request. Keep using the same branch afterwards.

## Rules that protect the project

- **No data in git.** Raw and cleaned data live in `data/` (ignored); the cleaned zip is attached to GitHub Releases. The pre-commit hook blocks data files and anything over 5 MB.
- **No secrets in git.** API keys go in `.env` (ignored). The hook blocks `.env` files and text that looks like an API key.
- **Data changes are versioned.** Whoever changes `build_subset.py` reruns it, runs `python3 pipeline/checksums.py --write`, commits the updated `data/checksums.sha256` and `report/cleaning_log.md` with the code, tags a new version (e.g. `v0.2-data`) and attaches the new `tailor_clean_data.zip` to a GitHub Release for that tag. Everyone then re-downloads and verifies.
- **Schema changes go in SQL files**, never only in someone's local database, so the database can always be rebuilt from the repo.
- **Milestones are tagged** (e.g. `v0.1-data`, `v0.2-extraction`, `v1.0-final`) so we can always return to a working state.
- **Before the final submission**, someone who did not write the code follows the README from a fresh clone.
