-- Tailor: Physical Design
-- CSDS 341 Final Project
-- Author: Ana Izma
--
-- Selected optimizations based on experimental results.
-- Run after the core schema and data have been loaded.

BEGIN;

-- Partial covering index for product-level review retrieval.
-- Median execution time: 14.460 ms -> 0.134 ms
-- Speedup: 107.91x

CREATE INDEX IF NOT EXISTS idx_review_asin_date_covering
ON review (asin, reviewed_on)
INCLUDE (review_id, rating)
WHERE NOT is_synthetic;


-- Materialized view for brand-level customer satisfaction.
-- Execution time: 48.931 ms -> 0.010 ms
-- Stores precomputed statistics for dashboard retrieval.

CREATE MATERIALIZED VIEW IF NOT EXISTS mv_brand_summary AS
SELECT
    bg.name AS brand_group,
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
JOIN brand_group bg ON b.group_id = bg.group_id
WHERE NOT r.is_synthetic
GROUP BY bg.name, b.name;


-- Update PostgreSQL planner statistics.

ANALYZE review;
ANALYZE mv_brand_summary;

COMMIT;

-- Refresh the materialized view after loading new reviews:
-- REFRESH MATERIALIZED VIEW mv_brand_summary;