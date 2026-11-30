-- Tailor: Index Performance Experiment
-- CSDS 341 Final Project
-- Author: Ana Izma

\timing on

-- Select the most-reviewed product once.
SELECT asin AS target_asin
FROM review
WHERE NOT is_synthetic
GROUP BY asin
ORDER BY COUNT(*) DESC, asin
LIMIT 1
\gset

\echo Target product: :target_asin

-- Update statistics and visibility information.
VACUUM ANALYZE review;

-- ==========================================
-- Experiment A: Baseline
-- ==========================================

\echo BASELINE

EXPLAIN (ANALYZE, BUFFERS)
SELECT review_id, rating, reviewed_on
FROM review
WHERE asin = :'target_asin'
    AND reviewed_on >= DATE '2017-01-01'
    AND reviewed_on < DATE '2018-01-01'
    AND NOT is_synthetic
ORDER BY reviewed_on;


-- ==========================================
-- Experiment B: Composite Index
-- ASIN first, date second
-- ==========================================

\echo COMPOSITE INDEX - ASIN FIRST

CREATE INDEX idx_exp_asin_date
ON review (asin, reviewed_on);

EXPLAIN (ANALYZE, BUFFERS)
SELECT review_id, rating, reviewed_on
FROM review
WHERE asin = :'target_asin'
    AND reviewed_on >= DATE '2017-01-01'
    AND reviewed_on < DATE '2018-01-01'
    AND NOT is_synthetic
ORDER BY reviewed_on;

SELECT pg_size_pretty(
    pg_relation_size('idx_exp_asin_date')
) AS index_size;

DROP INDEX idx_exp_asin_date;


-- ==========================================
-- Experiment C: Reversed Composite Index
-- Date first, ASIN second
-- ==========================================

\echo COMPOSITE INDEX - DATE FIRST

CREATE INDEX idx_exp_date_asin
ON review (reviewed_on, asin);

EXPLAIN (ANALYZE, BUFFERS)
SELECT review_id, rating, reviewed_on
FROM review
WHERE asin = :'target_asin'
    AND reviewed_on >= DATE '2017-01-01'
    AND reviewed_on < DATE '2018-01-01'
    AND NOT is_synthetic
ORDER BY reviewed_on;

SELECT pg_size_pretty(
    pg_relation_size('idx_exp_date_asin')
) AS index_size;

DROP INDEX idx_exp_date_asin;


-- ==========================================
-- Experiment D: Partial Covering Index
-- ==========================================

\echo COVERING INDEX

CREATE INDEX idx_exp_covering
ON review (asin, reviewed_on)
INCLUDE (review_id, rating)
WHERE NOT is_synthetic;

EXPLAIN (ANALYZE, BUFFERS)
SELECT review_id, rating, reviewed_on
FROM review
WHERE asin = :'target_asin'
    AND reviewed_on >= DATE '2017-01-01'
    AND reviewed_on < DATE '2018-01-01'
    AND NOT is_synthetic
ORDER BY reviewed_on;

SELECT pg_size_pretty(
    pg_relation_size('idx_exp_covering')
) AS index_size;

DROP INDEX idx_exp_covering;

\timing off