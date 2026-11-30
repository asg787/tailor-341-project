-- Tailor: Materialized View Experiment
-- CSDS 341 Final Project
-- Author: Ana Izma

\timing on

ANALYZE;

-- ==========================================
-- Experiment A: Standard aggregation
-- ==========================================

\echo STANDARD QUERY

EXPLAIN (ANALYZE, BUFFERS)
SELECT
    b.name AS brand,
    COUNT(*) AS total_reviews,
    ROUND(AVG(r.rating), 2) AS avg_rating,
    COUNT(*) FILTER (
        WHERE r.rating <= 2
    ) AS negative_reviews,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE r.rating <= 2
        ) / COUNT(*), 2
    ) AS negative_review_pct
FROM review r
JOIN product p ON r.asin = p.asin
JOIN brand b ON p.brand_id = b.brand_id
WHERE NOT r.is_synthetic
GROUP BY b.name
ORDER BY negative_review_pct DESC;

-- ==========================================
-- Experiment B: Materialized view
-- ==========================================

\echo CREATE MATERIALIZED VIEW

CREATE MATERIALIZED VIEW mv_exp_brand_summary AS
SELECT
    b.name AS brand,
    COUNT(*) AS total_reviews,
    ROUND(AVG(r.rating), 2) AS avg_rating,
    COUNT(*) FILTER (
        WHERE r.rating <= 2
    ) AS negative_reviews,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE r.rating <= 2
        ) / COUNT(*), 2
    ) AS negative_review_pct
FROM review r
JOIN product p ON r.asin = p.asin
JOIN brand b ON p.brand_id = b.brand_id
WHERE NOT r.is_synthetic
GROUP BY b.name;

ANALYZE mv_exp_brand_summary;

\echo MATERIALIZED VIEW QUERY

EXPLAIN (ANALYZE, BUFFERS)
SELECT *
FROM mv_exp_brand_summary
ORDER BY negative_review_pct DESC;

-- Measure storage requirements.

\echo MATERIALIZED VIEW SIZE

SELECT pg_size_pretty(
    pg_total_relation_size('mv_exp_brand_summary')
) AS view_size;

-- Measure the cost of updating the view.

\echo REFRESH MATERIALIZED VIEW

REFRESH MATERIALIZED VIEW mv_exp_brand_summary;

-- Clean up experimental view.

DROP MATERIALIZED VIEW mv_exp_brand_summary;

\timing off