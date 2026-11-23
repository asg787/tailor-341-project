# How we work

## One-time setup (each teammate)

```bash
git clone https://github.com/asg787/tailor-341-project.git
cd tailor-341-project
git config core.hooksPath .githooks     # turn on the safety checks
cp .env.example .env                    # add your own API key / database settings
```

Then get the data (README, Option A) and check it matches everyone else's:

```bash
python3 pipeline/checksums.py
```

## Daily workflow

1. **Never commit straight to `main`.** Start each piece of work on its own branch from an up-to-date `main`:
   ```bash
   git switch main && git pull
   git switch -c <area>/<short-description>      # e.g. llm/prompt-v1, sql/workload-queries
   ```
   Areas: `data/`, `sql/`, `llm/`, `eval/`, `app/`, `report/`.
2. **Commit small and often**, with a message that says what changed and why:
   `sql: add composite index on review(asin, reviewed_on) for brand trend query`
3. **Push and open a pull request** into `main`:
   ```bash
   git push -u origin <branch-name>
   ```
4. **One teammate reviews** and merges. Delete the branch after merging.

## Rules that protect the project

- **No data in git.** Raw and cleaned data live in `data/` (ignored) and the shared drive. The pre-commit hook blocks data files and anything over 5 MB.
- **No secrets in git.** API keys go in `.env` (ignored). The hook blocks `.env` files and text that looks like an API key.
- **Data changes are versioned.** Whoever changes `build_subset.py` reruns it, runs `python3 pipeline/checksums.py --write`, commits the updated `data/checksums.sha256` and `report/cleaning_log.md` with the code, and uploads the new zip. Everyone then re-downloads and verifies.
- **Schema changes go in SQL files**, never only in someone's local database, so the database can always be rebuilt from the repo.
- **Milestones are tagged** (e.g. `v0.1-data`, `v0.2-extraction`, `v1.0-final`) so we can always return to a working state.
- **Before the final submission**, someone who did not write the code follows the README from a fresh clone.
