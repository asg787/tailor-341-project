-- 03_extraction_schema.sql
-- Person 2 (LLM pipeline + data quality): provenance tables and the validation trigger.
-- Run after 01_schema.sql and 02_seed_lookups.sql:
--   docker compose exec db psql -U tailor -d tailor -f sql/03_extraction_schema.sql
--
-- Flow: the extraction script (or a human labeler) inserts ONE row into `extraction`
-- per review per run, holding the raw JSON. An AFTER INSERT trigger validates it:
--   valid   -> facts land in review_aspect + review_issue (all of a review's facts or none)
--   invalid -> one quarantine row per problem found; no facts are written
--
-- Expected `raw` shape (the prompt asks for exactly this):
-- {
--   "aspects": [
--     { "aspect": "fit", "sentiment": -1, "evidence": "it runs really small",
--       "issues": [ { "issue": "runs_small", "evidence": "it runs really small" } ] }
--   ]
-- }
-- An empty "aspects" list is valid (the review talks about none of our aspects).

BEGIN;

-- ---------------------------------------------------------------------------
-- 1. One row per LLM run or per human labeler
-- ---------------------------------------------------------------------------
CREATE TABLE extraction_run (
    run_id          integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source          varchar(5)  NOT NULL CHECK (source IN ('llm', 'human')),
    model           text,                    -- LLM model id; NULL for human runs
    prompt_version  text        NOT NULL,    -- e.g. v1, v2; labeling-guide version for human runs
    instructions    text        NOT NULL,    -- full prompt text or labeling guide
    labeler         text,                    -- human runs only
    started_at      timestamptz NOT NULL DEFAULT now(),
    finished_at     timestamptz,
    CONSTRAINT run_source_fields CHECK (
        (source = 'llm'   AND model IS NOT NULL AND labeler IS NULL) OR
        (source = 'human' AND model IS NULL     AND labeler IS NOT NULL)
    ),
    CONSTRAINT run_times CHECK (finished_at IS NULL OR finished_at >= started_at)
);

-- ---------------------------------------------------------------------------
-- 2. Raw output: one row per review per run (provenance + cost)
-- ---------------------------------------------------------------------------
CREATE TABLE extraction (
    run_id         integer     NOT NULL REFERENCES extraction_run (run_id),
    review_id      bigint      NOT NULL REFERENCES review (review_id),
    raw            jsonb       NOT NULL,     -- the response exactly as returned
    incentivized   boolean,                  -- OPTIONAL: review discloses a free/discounted product
    input_tokens   integer     CHECK (input_tokens  >= 0),
    output_tokens  integer     CHECK (output_tokens >= 0),
    latency_ms     integer     CHECK (latency_ms    >= 0),
    created_at     timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (run_id, review_id)           -- re-running a crashed script cannot double-insert
);

-- ---------------------------------------------------------------------------
-- 3. Validated facts
-- ---------------------------------------------------------------------------
CREATE TABLE review_aspect (
    run_id       integer     NOT NULL,
    review_id    bigint      NOT NULL,
    aspect_code  varchar(20) NOT NULL REFERENCES aspect (aspect_code),
    sentiment    smallint    NOT NULL CHECK (sentiment IN (-1, 0, 1)),
    evidence     text        NOT NULL CHECK (length(btrim(evidence)) > 0),
    PRIMARY KEY (run_id, review_id, aspect_code),
    FOREIGN KEY (run_id, review_id) REFERENCES extraction (run_id, review_id) ON DELETE CASCADE
);

CREATE TABLE review_issue (
    run_id       integer     NOT NULL,
    review_id    bigint      NOT NULL,
    aspect_code  varchar(20) NOT NULL,
    issue_code   varchar(40) NOT NULL,
    evidence     text        NOT NULL CHECK (length(btrim(evidence)) > 0),
    PRIMARY KEY (run_id, review_id, issue_code),
    -- the issue must hang off an aspect row of the same review in the same run
    FOREIGN KEY (run_id, review_id, aspect_code)
        REFERENCES review_aspect (run_id, review_id, aspect_code) ON DELETE CASCADE,
    -- composite FK: an issue can only appear under its own aspect (e.g. runs_small under fit)
    FOREIGN KEY (issue_code, aspect_code) REFERENCES issue (issue_code, aspect_code)
);

-- ---------------------------------------------------------------------------
-- 4. Rejected output, with the reason
-- ---------------------------------------------------------------------------
CREATE TABLE quarantine (
    run_id     integer     NOT NULL,
    review_id  bigint      NOT NULL,
    reason     varchar(40) NOT NULL CHECK (reason IN (
                   'bad_json_shape', 'unknown_aspect', 'duplicate_aspect', 'bad_sentiment',
                   'unknown_issue', 'issue_aspect_mismatch', 'evidence_missing',
                   'evidence_not_in_review', 'constraint_violation')),
    detail     text,
    PRIMARY KEY (run_id, review_id, reason),
    FOREIGN KEY (run_id, review_id) REFERENCES extraction (run_id, review_id) ON DELETE CASCADE
);

-- ---------------------------------------------------------------------------
-- 5. Helpers
-- ---------------------------------------------------------------------------
-- Normalize text before the evidence check: LLMs change case, quotes and spacing
-- when quoting, so compare lower-cased letters/digits with single spaces.
CREATE FUNCTION normalize_text(t text) RETURNS text
LANGUAGE sql IMMUTABLE AS $$
    SELECT btrim(regexp_replace(regexp_replace(lower(coalesce(t, '')),
                 '[^a-z0-9]+', ' ', 'g'), '\s+', ' ', 'g'));
$$;

-- ---------------------------------------------------------------------------
-- 6. Validation trigger
-- ---------------------------------------------------------------------------
CREATE FUNCTION validate_extraction() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    review_text  text;
    a            jsonb;
    i            jsonb;
    a_code       text;
    i_code       text;
    seen         text[] := '{}';
    problems     int := 0;
BEGIN
    SELECT normalize_text(r.title || ' ' || r.body) INTO review_text
    FROM review r WHERE r.review_id = NEW.review_id;

    -- Shape check: must be {"aspects": [ ... ]}
    IF jsonb_typeof(NEW.raw) <> 'object' OR jsonb_typeof(NEW.raw -> 'aspects') IS DISTINCT FROM 'array' THEN
        INSERT INTO quarantine VALUES (NEW.run_id, NEW.review_id, 'bad_json_shape',
                                       left(NEW.raw::text, 500));
        RETURN NULL;
    END IF;

    -- Pass 1: collect every problem; write nothing to the fact tables yet.
    FOR a IN SELECT * FROM jsonb_array_elements(NEW.raw -> 'aspects') LOOP
        a_code := a ->> 'aspect';

        IF NOT EXISTS (SELECT 1 FROM aspect WHERE aspect_code = a_code) THEN
            INSERT INTO quarantine VALUES (NEW.run_id, NEW.review_id, 'unknown_aspect', a_code)
                ON CONFLICT DO NOTHING;
            problems := problems + 1;
        ELSIF a_code = ANY (seen) THEN
            INSERT INTO quarantine VALUES (NEW.run_id, NEW.review_id, 'duplicate_aspect', a_code)
                ON CONFLICT DO NOTHING;
            problems := problems + 1;
        END IF;
        seen := seen || a_code;

        IF (a -> 'sentiment') IS NULL OR (a ->> 'sentiment') NOT IN ('-1', '0', '1') THEN
            INSERT INTO quarantine VALUES (NEW.run_id, NEW.review_id, 'bad_sentiment',
                                           a_code || ': ' || coalesce(a ->> 'sentiment', 'missing'))
                ON CONFLICT DO NOTHING;
            problems := problems + 1;
        END IF;

        IF normalize_text(a ->> 'evidence') = '' THEN
            INSERT INTO quarantine VALUES (NEW.run_id, NEW.review_id, 'evidence_missing', a_code)
                ON CONFLICT DO NOTHING;
            problems := problems + 1;
        ELSIF position(normalize_text(a ->> 'evidence') IN review_text) = 0 THEN
            INSERT INTO quarantine VALUES (NEW.run_id, NEW.review_id, 'evidence_not_in_review',
                                           a_code || ': ' || (a ->> 'evidence'))
                ON CONFLICT DO NOTHING;
            problems := problems + 1;
        END IF;

        FOR i IN SELECT * FROM jsonb_array_elements(coalesce(a -> 'issues', '[]'::jsonb)) LOOP
            i_code := i ->> 'issue';
            IF NOT EXISTS (SELECT 1 FROM issue WHERE issue_code = i_code) THEN
                INSERT INTO quarantine VALUES (NEW.run_id, NEW.review_id, 'unknown_issue', i_code)
                    ON CONFLICT DO NOTHING;
                problems := problems + 1;
            ELSIF NOT EXISTS (SELECT 1 FROM issue WHERE issue_code = i_code AND aspect_code = a_code) THEN
                INSERT INTO quarantine VALUES (NEW.run_id, NEW.review_id, 'issue_aspect_mismatch',
                                               i_code || ' under ' || coalesce(a_code, 'NULL'))
                    ON CONFLICT DO NOTHING;
                problems := problems + 1;
            END IF;

            IF normalize_text(coalesce(i ->> 'evidence', a ->> 'evidence')) = ''
               OR position(normalize_text(coalesce(i ->> 'evidence', a ->> 'evidence')) IN review_text) = 0 THEN
                INSERT INTO quarantine VALUES (NEW.run_id, NEW.review_id, 'evidence_not_in_review',
                                               coalesce(i_code, 'NULL') || ': ' || coalesce(i ->> 'evidence', ''))
                    ON CONFLICT DO NOTHING;
                problems := problems + 1;
            END IF;
        END LOOP;
    END LOOP;

    IF problems > 0 THEN
        RETURN NULL;   -- the raw row stays in `extraction` (provenance); no facts written
    END IF;

    -- Pass 2: write all facts for this review atomically.
    -- The BEGIN ... EXCEPTION block is a savepoint: if any insert fails (for example a
    -- constraint we did not pre-check), every fact row from this block is rolled back,
    -- but the quarantine row below still commits with the outer transaction.
    BEGIN
        FOR a IN SELECT * FROM jsonb_array_elements(NEW.raw -> 'aspects') LOOP
            INSERT INTO review_aspect (run_id, review_id, aspect_code, sentiment, evidence)
            VALUES (NEW.run_id, NEW.review_id, a ->> 'aspect', (a ->> 'sentiment')::smallint, a ->> 'evidence');

            INSERT INTO review_issue (run_id, review_id, aspect_code, issue_code, evidence)
            SELECT NEW.run_id, NEW.review_id, a ->> 'aspect', iss.value ->> 'issue',
                   coalesce(iss.value ->> 'evidence', a ->> 'evidence')
            FROM jsonb_array_elements(coalesce(a -> 'issues', '[]'::jsonb)) AS iss;
        END LOOP;
    EXCEPTION WHEN OTHERS THEN
        INSERT INTO quarantine VALUES (NEW.run_id, NEW.review_id, 'constraint_violation', SQLERRM)
            ON CONFLICT DO NOTHING;
    END;

    RETURN NULL;
END;
$$;

CREATE TRIGGER extraction_validate
AFTER INSERT ON extraction
FOR EACH ROW EXECUTE FUNCTION validate_extraction();

COMMIT;
