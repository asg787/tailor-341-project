#!/usr/bin/env python3
"""LLM extraction for Tailor (Person 2).

WHAT THIS PART DOES:
Sends reviews to Groq in batches, stores each review's raw JSON in
'extraction', and lets the validation trigger (sql/03_extraction_schema.sql)
move good facts into review_aspect / review_issue and bad ones into quarantine.

Usage:
    pip install "psycopg[binary]" certifi
    python3 pipeline/extract.py --prompt-version v1 --n 200            # new run
    python3 pipeline/extract.py --run-id 1 --n 5000                    # resume / extend run 1
    python3 pipeline/extract.py --prompt-version v2 --n 500            # v2 on the first 500 of the same sample
    python3 pipeline/extract.py --prompt-version v1 --n 20 --fake      # test without calling the API

Settings come from .env (NEVER COMMIT):
    GROQ_API_KEY=...
    LLM_MODEL=...                      # model id from console.groq.com/docs/models
    PGHOST=localhost  PGPORT=5434  PGDATABASE=tailor  PGUSER=tailor  PGPASSWORD=tailor
"""

import argparse
import json
import os
import random
import ssl
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
import psycopg

try:
    import certifi
    SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    SSL_CONTEXT = ssl.create_default_context()

ROOT = Path(__file__).resolve().parent.parent
PROMPTS = ROOT / "pipeline" / "prompts"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"


# Reads the settings (API key, model, database login) from the .env file.
def load_env():
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


# Connects to our Postgres database
def connect():
    return psycopg.connect(
        host=os.environ.get("PGHOST", "localhost"),
        port=os.environ.get("PGPORT", "5434"),
        dbname=os.environ.get("PGDATABASE", "tailor"),
        user=os.environ.get("PGUSER", "tailor"),
        password=os.environ.get("PGPASSWORD", "tailor"),
        autocommit=True,  # each review commits on its own, so a crash loses nothing
    )


# Loads the prompt file and fills in the list of allowed aspects and issues
# from the database, so the AI only uses categories we actually have
def build_template(conn, version):
    text = (PROMPTS / f"{version}.txt").read_text()
    aspects = conn.execute("SELECT aspect_code, label FROM aspect ORDER BY aspect_code").fetchall()
    issues = conn.execute(
        "SELECT issue_code, aspect_code, label FROM issue ORDER BY aspect_code, issue_code").fetchall()
    return text.replace("{aspects}", "\n".join(f"- {a}: {l}" for a, l in aspects)) \
               .replace("{issues}", "\n".join(f"- {i} -> {a}: {l}" for i, a, l in issues))


# Picks which reviews to send to the AI: a fair mix across brands and star
# ratings, always in the same order, skipping ones this run already finished
def sample_reviews(conn, n, seed, run_id=None):
    return conn.execute(
        """
        WITH eligible AS (
            SELECT r.review_id, r.title, r.body, p.brand_id, r.rating,
                   row_number() OVER (PARTITION BY p.brand_id, r.rating
                                      ORDER BY md5(r.review_id::text || %(seed)s)) AS rn
            FROM review r JOIN product p ON p.asin = r.asin
            WHERE NOT r.is_synthetic
              AND array_length(regexp_split_to_array(btrim(r.body), '\\s+'), 1) >= 20
        ), ordered AS (
            SELECT review_id, title, body
            FROM eligible
            ORDER BY rn, md5(review_id::text || %(seed)s)
            LIMIT %(n)s
        )
        SELECT o.review_id, o.title, o.body FROM ordered o
        WHERE NOT EXISTS (SELECT 1 FROM extraction e
                          WHERE e.run_id = %(run_id)s AND e.review_id = o.review_id)
        """,
        {"seed": str(seed), "n": n, "run_id": run_id},
    ).fetchall()


# Error used when a request is too big for Groq's free limit so we know to split the batch into smaller pieces
class RequestTooLarge(Exception):
    pass


# Sends the prompt to Groq and returns the AI's answer.
# If Groq is busy or rate-limited, it waits and tries again.
def call_groq(prompt, model, n_reviews=20, retries=12):
    model_id = model.split("/", 1)[1]
    use_json_mode = True
    low_reasoning = "gpt-oss" in model_id 
    for attempt in range(retries):
        payload = {"model": model_id, "temperature": 0, "max_tokens": 1500 + 350 * n_reviews,
                   "messages": [{"role": "user", "content": prompt}]}
        if use_json_mode:
            payload["response_format"] = {"type": "json_object"}
        if low_reasoning:
            payload["reasoning_effort"] = "low"
        req = urllib.request.Request(
            GROQ_URL, data=json.dumps(payload).encode(), method="POST",
            headers={"Content-Type": "application/json", "Authorization": "Bearer " + os.environ["GROQ_API_KEY"],
                     "User-Agent": "tailor-extract/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=120, context=SSL_CONTEXT) as resp:
                data = json.load(resp)
            text = data["choices"][0]["message"]["content"] or ""
            usage = data.get("usage") or {}
            return text, usage.get("prompt_tokens"), usage.get("completion_tokens")
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors="replace")[:400]
            if e.code == 400 and use_json_mode and "response_format" in msg:
                use_json_mode = False 
                continue
            if e.code == 400 and low_reasoning and "reasoning" in msg:
                low_reasoning = False
                continue
            if e.code in (429, 500, 502, 503, 504) and attempt < retries - 1:
                retry_after = e.headers.get("retry-after")
                wait = float(retry_after) if retry_after and retry_after.replace(".", "").isdigit() \
                    else min(120, 2 ** attempt * 5)
                wait = min(wait, 300) + random.uniform(0, 3)
                reason = "rate limit" if e.code == 429 else "busy"
                print(f"  Groq {reason} (HTTP {e.code}), retry {attempt + 1}/{retries - 1} in {wait:.0f}s",
                      file=sys.stderr)
                time.sleep(wait)
                continue
            if e.code == 413 or (e.code == 400 and "too large" in msg.lower()):
                raise RequestTooLarge(msg)
            if e.code in (401, 403):
                raise SystemExit(f"Groq rejected the key (HTTP {e.code}). Check GROQ_API_KEY in .env.\n{msg}")
            if e.code == 404:
                raise SystemExit(f"Groq has no model {model_id!r}. Copy an id from console.groq.com/docs/models into LLM_MODEL.")
            raise SystemExit(f"Groq error {e.code}: {msg}\nNothing is lost; rerun with --run-id to continue.")
        except (urllib.error.URLError, TimeoutError, KeyError, IndexError) as e:
            if attempt < retries - 1:
                wait = min(120, 2 ** attempt * 5)
                print(f"  network problem ({type(e).__name__}), retry {attempt + 1}/{retries - 1} in {wait}s",
                      file=sys.stderr)
                time.sleep(wait)
                continue
            raise SystemExit(f"Groq call failed: {e!r}. Nothing is lost; rerun with --run-id to continue.")


# Turns the AI's text answer into usable data (JSON), even if the AI added extra text around it.
def extract_json(text):
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else text
        text = text.rsplit("```", 1)[0]
    try:
        return json.loads(text)
    except ValueError:
        start, end = text.find("{"), text.rfind("}")
        if start != -1 and end > start:
            return json.loads(text[start:end + 1])
        raise


# Pretend AI answer used with --fake, so we can test without calling Groq.
def fake_response(batch):
    return json.dumps({"results": [{"review_id": r[0], "aspects": []} for r in batch]}), 0, 0


# Puts a group of reviews into plain text so they can be pasted into the prompt.
def format_reviews(batch, max_chars=2000):
    parts = []
    for review_id, title, body in batch:
        parts.append(f"review_id: {review_id}\ntitle: {title}\nbody: {body[:max_chars]}\n")
    return "\n".join(parts)


# Main program: starts/continues a run, sends reviews to Groq in small
# groups, saves each answer to the database, and prints a summary at the end.
def main():
    load_env()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--prompt-version", default="v1", help="file in pipeline/prompts/ (new runs)")
    ap.add_argument("--run-id", type=int, help="resume or extend an existing run")
    ap.add_argument("--n", type=int, default=200, help="sample size (the run covers the first N)")
    ap.add_argument("--batch-size", type=int, default=8, help="reviews per API request")
    ap.add_argument("--sleep", type=float, default=30.0, help="seconds between requests (free-tier limits)")
    ap.add_argument("--seed", default="tailor", help="sample seed; keep the same for every run")
    ap.add_argument("--fake", action="store_true", help="do not call the API")
    args = ap.parse_args()

    if args.fake:
        model = "fake"
    else:
        if not os.environ.get("LLM_MODEL"):
            raise SystemExit("Set LLM_MODEL in .env to a model id from console.groq.com/docs/models.")
        model = f"groq/{os.environ['LLM_MODEL']}"

    with connect() as conn:
        if args.run_id:
            row = conn.execute("SELECT prompt_version, instructions, model FROM extraction_run WHERE run_id = %s",
                               (args.run_id,)).fetchone()
            if not row:
                raise SystemExit(f"No run {args.run_id}.")
            version, template, model = row
            run_id = args.run_id
            if model != "fake" and not model.startswith("groq/"):
                raise SystemExit(f"Run {run_id} used {model}; only Groq runs are supported. "
                                 "Start a new run (omit --run-id).")
            print(f"Resuming run {run_id} ({version}, {model})")
        else:
            version = args.prompt_version
            template = build_template(conn, version)
            run_id = conn.execute(
                """INSERT INTO extraction_run (source, model, prompt_version, instructions)
                   VALUES ('llm', %s, %s, %s) RETURNING run_id""",
                (model, version, template)).fetchone()[0]
            print(f"Started run {run_id} ({version}, {model})")

        if model != "fake" and not os.environ.get("GROQ_API_KEY"):
            raise SystemExit(f"Set GROQ_API_KEY in .env first (run {run_id} uses {model}).")
        sleep, batch_size = args.sleep, args.batch_size

        todo = sample_reviews(conn, args.n, args.seed, run_id)
        print(f"{len(todo)} reviews to process, {batch_size} per request")

        queue = [todo[i:i + batch_size] for i in range(0, len(todo), batch_size)]
        done = 0
        while queue:
            batch = queue.pop(0)
            prompt = template.replace("{reviews}", format_reviews(batch))
            t0 = time.monotonic()
            if model == "fake":
                text, tok_in, tok_out = fake_response(batch)
            else:
                try:
                    text, tok_in, tok_out = call_groq(prompt, model, len(batch))
                except RequestTooLarge:
                    if len(batch) == 1:
                        raise SystemExit("One review is larger than Groq's per-minute limit; "
                                         "rerun with a smaller --n or another model.")
                    half = len(batch) // 2
                    print(f"  request too large for the free tier, splitting into {half} + {len(batch) - half}",
                          file=sys.stderr)
                    queue[:0] = [batch[:half], batch[half:]]
                    time.sleep(sleep)
                    continue
            latency = int((time.monotonic() - t0) * 1000)

            try:
                results = {int(r["review_id"]): r for r in extract_json(text)["results"]}
            except (ValueError, KeyError, TypeError):
                results = {}
            share = len(batch)
            for review_id, _, _ in batch:
                r = results.get(review_id)
                raw = {"aspects": r.get("aspects")} if isinstance(r, dict) else {"_unparsed": text[:5000]}
                conn.execute(
                    """INSERT INTO extraction (run_id, review_id, raw, input_tokens, output_tokens, latency_ms)
                       VALUES (%s, %s, %s, %s, %s, %s) ON CONFLICT DO NOTHING""",
                    (run_id, review_id, json.dumps(raw),
                     tok_in // share if tok_in else None, tok_out // share if tok_out else None,
                     latency // share))
            done += len(batch)
            print(f"  {done}/{len(todo)}", flush=True)
            if model != "fake" and queue:
                time.sleep(sleep)

        conn.execute("UPDATE extraction_run SET finished_at = now() WHERE run_id = %s", (run_id,))
        ok, bad, total = conn.execute(
            """SELECT count(DISTINCT a.review_id), count(DISTINCT q.review_id), count(DISTINCT e.review_id)
               FROM extraction e
               LEFT JOIN review_aspect a USING (run_id, review_id)
               LEFT JOIN quarantine q USING (run_id, review_id)
               WHERE e.run_id = %s""", (run_id,)).fetchone()
        print(f"Run {run_id}: {total} reviews stored, {ok} with validated aspects, {bad} quarantined.")


if __name__ == "__main__":
    main()
