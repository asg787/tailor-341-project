-- Tailor: Baseline Performance Evaluation
-- CSDS 341 Final Project
-- Author: Ana Izma
--
-- Measure query performance before adding indexes.

-- Update PostgreSQL table statistics.
ANALYZE;

-- Experiment 1: Brand-level customer satisfaction

EXPLAIN (ANALYZE, BUFFERS)
SELECT
    b.name AS brand,
    COUNT(*) AS total_reviews,
    ROUND(AVG(r.rating), 2) AS avg_rating
FROM review r
JOIN product p ON r.asin = p.asin
JOIN brand b ON p.brand_id = b.brand_id
WHERE NOT r.is_synthetic
GROUP BY b.name;


-- Experiment 2: Product reviews within a date range

EXPLAIN (ANALYZE, BUFFERS)
SELECT
    r.review_id,
    r.rating,
    r.reviewed_on
FROM review r
WHERE r.asin = (
    SELECT asin
    FROM review
    WHERE NOT is_synthetic
    GROUP BY asin
    ORDER BY COUNT(*) DESC, asin
    LIMIT 1
)
AND r.reviewed_on >= DATE '2017-01-01'
AND r.reviewed_on < DATE '2018-01-01'
AND NOT r.is_synthetic
ORDER BY r.reviewed_on;


-- Experiment 3: Brand-specific quarterly ratings

EXPLAIN (ANALYZE, BUFFERS)
SELECT
    DATE_TRUNC('quarter', r.reviewed_on)::date AS quarter,
    COUNT(*) AS total_reviews,
    ROUND(AVG(r.rating), 2) AS avg_rating
FROM review r
JOIN product p ON r.asin = p.asin
JOIN brand b ON p.brand_id = b.brand_id
WHERE b.name = 'Columbia'
AND NOT r.is_synthetic
GROUP BY DATE_TRUNC('quarter', r.reviewed_on)::date
ORDER BY quarter;