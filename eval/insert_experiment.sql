-- Tailor: Index Insertion Overhead Experiment
-- CSDS 341 Final Project
-- Author: Ana Izma

\timing on

-- Create a temporary sample of 10,000 reviews.
CREATE TEMP TABLE insert_sample AS
SELECT *
FROM review
WHERE NOT is_synthetic
ORDER BY review_id
LIMIT 10000;

-- Copy the review table and its existing indexes.
CREATE TEMP TABLE review_test
(LIKE review INCLUDING ALL);

-- Load the existing dataset.
INSERT INTO review_test
SELECT * FROM review;

-- Prepare unique IDs for the new reviews.
UPDATE insert_sample
SET review_id = review_id + (
    SELECT MAX(review_id) FROM review
),
reviewer_id = 'test_' || review_id::text;

-- ==========================================
-- Experiment A: Baseline
-- ==========================================

\echo BASELINE INSERT

BEGIN;

EXPLAIN (ANALYZE, BUFFERS)
INSERT INTO review_test
SELECT * FROM insert_sample;

ROLLBACK;

-- ==========================================
-- Experiment B: ASIN-first composite index
-- ==========================================

CREATE INDEX idx_test_asin_date
ON review_test (asin, reviewed_on);

\echo ASIN FIRST INSERT

BEGIN;

EXPLAIN (ANALYZE, BUFFERS)
INSERT INTO review_test
SELECT * FROM insert_sample;

ROLLBACK;

DROP INDEX idx_test_asin_date;

-- ==========================================
-- Experiment C: Date-first composite index
-- ==========================================

CREATE INDEX idx_test_date_asin
ON review_test (reviewed_on, asin);

\echo DATE FIRST INSERT

BEGIN;

EXPLAIN (ANALYZE, BUFFERS)
INSERT INTO review_test
SELECT * FROM insert_sample;

ROLLBACK;

DROP INDEX idx_test_date_asin;

-- ==========================================
-- Experiment D: Partial covering index
-- ==========================================

CREATE INDEX idx_test_covering
ON review_test (asin, reviewed_on)
INCLUDE (review_id, rating)
WHERE NOT is_synthetic;

\echo COVERING INDEX INSERT

BEGIN;

EXPLAIN (ANALYZE, BUFFERS)
INSERT INTO review_test
SELECT * FROM insert_sample;

ROLLBACK;

DROP INDEX idx_test_covering;

-- Clean up temporary tables.
DROP TABLE review_test;
DROP TABLE insert_sample;

\timing off