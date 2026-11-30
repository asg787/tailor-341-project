-- accuracy.sql: how well an LLM run matches the hand labels, per aspect and for issues.
-- Usage (run 7 = prompt v1; repeat with the v2 run id):
--   docker compose exec -T db psql -U tailor -d tailor -v llm_run=7 < eval/accuracy.sql
--
-- Gold = all human runs together (each labeler covered different reviews).
-- Only reviews that are both hand-labeled and in the LLM run are scored.
-- A quarantined LLM output counts as "predicted nothing" for that review, so the
-- quarantine rate lowers recall, as it should.

\echo 'Aspect detection and sentiment, LLM run' :llm_run

WITH scored AS (
    SELECT DISTINCT h.review_id
    FROM extraction h JOIN extraction_run r ON r.run_id = h.run_id AND r.source = 'human'
    JOIN extraction l ON l.review_id = h.review_id AND l.run_id = :llm_run
),
gold AS (
    SELECT a.review_id, a.aspect_code, a.sentiment
    FROM review_aspect a JOIN extraction_run r ON r.run_id = a.run_id AND r.source = 'human'
    WHERE a.review_id IN (SELECT review_id FROM scored)
),
pred AS (
    SELECT review_id, aspect_code, sentiment
    FROM review_aspect
    WHERE run_id = :llm_run AND review_id IN (SELECT review_id FROM scored)
),
pairs AS (
    SELECT coalesce(g.aspect_code, p.aspect_code) AS aspect_code,
           g.review_id IS NOT NULL AS in_gold,
           p.review_id IS NOT NULL AS in_pred,
           g.sentiment = p.sentiment AS same_sentiment
    FROM gold g FULL JOIN pred p USING (review_id, aspect_code)
),
per_aspect AS (
    SELECT aspect_code,
           count(*) FILTER (WHERE in_gold AND in_pred)     AS tp,
           count(*) FILTER (WHERE in_pred AND NOT in_gold) AS fp,
           count(*) FILTER (WHERE in_gold AND NOT in_pred) AS fn,
           count(*) FILTER (WHERE same_sentiment)          AS sentiment_agree
    FROM pairs GROUP BY ROLLUP (aspect_code)
)
SELECT coalesce(aspect_code, 'ALL')                                       AS aspect,
       tp, fp, fn,
       round(tp::numeric / nullif(tp + fp, 0), 2)                         AS precision,
       round(tp::numeric / nullif(tp + fn, 0), 2)                         AS recall,
       round(2.0 * tp / nullif(2 * tp + fp + fn, 0), 2)                   AS f1,
       round(sentiment_agree::numeric / nullif(tp, 0), 2)                 AS sentiment_acc
FROM per_aspect
ORDER BY aspect_code NULLS LAST;

\echo 'Issue detection, LLM run' :llm_run

WITH scored AS (
    SELECT DISTINCT h.review_id
    FROM extraction h JOIN extraction_run r ON r.run_id = h.run_id AND r.source = 'human'
    JOIN extraction l ON l.review_id = h.review_id AND l.run_id = :llm_run
),
gold AS (
    SELECT DISTINCT i.review_id, i.issue_code
    FROM review_issue i JOIN extraction_run r ON r.run_id = i.run_id AND r.source = 'human'
    WHERE i.review_id IN (SELECT review_id FROM scored)
),
pred AS (
    SELECT review_id, issue_code FROM review_issue
    WHERE run_id = :llm_run AND review_id IN (SELECT review_id FROM scored)
),
c AS (
    SELECT count(*) FILTER (WHERE g.review_id IS NOT NULL AND p.review_id IS NOT NULL) AS tp,
           count(*) FILTER (WHERE g.review_id IS NULL)                                 AS fp,
           count(*) FILTER (WHERE p.review_id IS NULL)                                 AS fn
    FROM gold g FULL JOIN pred p USING (review_id, issue_code)
)
SELECT (SELECT count(*) FROM scored) AS reviews_scored, tp, fp, fn,
       round(tp::numeric / nullif(tp + fp, 0), 2)       AS precision,
       round(tp::numeric / nullif(tp + fn, 0), 2)       AS recall,
       round(2.0 * tp / nullif(2 * tp + fp + fn, 0), 2) AS f1
FROM c;

\echo 'Quarantine rate for every run'

SELECT r.run_id, r.source, coalesce(r.model, r.labeler) AS who, r.prompt_version,
       count(e.review_id)                                                  AS reviews,
       count(DISTINCT q.review_id)                                         AS quarantined,
       round(100.0 * count(DISTINCT q.review_id) / nullif(count(e.review_id), 0), 1) AS pct_quarantined
FROM extraction_run r
LEFT JOIN extraction e ON e.run_id = r.run_id
LEFT JOIN (SELECT DISTINCT run_id, review_id FROM quarantine) q
       ON q.run_id = e.run_id AND q.review_id = e.review_id
GROUP BY r.run_id ORDER BY r.run_id;
