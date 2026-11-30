-- Tailor: Query Workload
-- CSDS 341 Final Project
-- Author: Ana Izma

-- Q1: Brand Rating and Customer Satisfaction
-- Compare brands by review volume, average rating,
-- and percentage of reviews with 1 or 2 stars.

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
GROUP BY bg.name, b.name
ORDER BY negative_review_pct DESC;


-- Q2: Quarterly Brand Rating Trends
-- Track changes in customer satisfaction by brand
-- and quarter using a window function.

WITH quarterly_ratings AS (
    SELECT
        b.name AS brand,
        DATE_TRUNC('quarter', r.reviewed_on)::date AS quarter,
        COUNT(*) AS total_reviews,
        AVG(r.rating) AS avg_rating
    FROM review r
    JOIN product p ON r.asin = p.asin
    JOIN brand b ON p.brand_id = b.brand_id
    WHERE NOT r.is_synthetic
    GROUP BY
        b.name,
        DATE_TRUNC('quarter', r.reviewed_on)::date
)
SELECT
    brand,
    quarter,
    total_reviews,
    ROUND(avg_rating, 2) AS avg_rating,
    ROUND(
        LAG(avg_rating) OVER (
            PARTITION BY brand
            ORDER BY quarter
        ), 2
    ) AS previous_rating,
    ROUND(
        avg_rating - LAG(avg_rating) OVER (
            PARTITION BY brand
            ORDER BY quarter
        ), 2
    ) AS rating_change
FROM quarterly_ratings
ORDER BY brand, quarter;


-- Q3: Customer Satisfaction by Size
-- Compare ratings across standardized clothing sizes
-- to identify potential sizing problems.

SELECT
    b.name AS brand,
    s.standard_size,
    COUNT(*) AS total_reviews,
    ROUND(AVG(r.rating), 2) AS avg_rating,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE r.rating <= 2
        ) / COUNT(*), 2
    ) AS negative_review_pct
FROM review r
JOIN product p ON r.asin = p.asin
JOIN brand b ON p.brand_id = b.brand_id
JOIN size s ON r.size_label = s.size_label
WHERE NOT r.is_synthetic
    AND s.standard_size IS NOT NULL
GROUP BY b.name, s.standard_size
HAVING COUNT(*) >= 30
ORDER BY b.name, negative_review_pct DESC;


-- Q4: Customer Satisfaction by Color
-- Compare ratings across standardized color families
-- to identify potential color-related problems.

SELECT
    b.name AS brand,
    c.color_family,
    COUNT(*) AS total_reviews,
    ROUND(AVG(r.rating), 2) AS avg_rating,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE r.rating <= 2
        ) / COUNT(*), 2
    ) AS negative_review_pct
FROM review r
JOIN product p ON r.asin = p.asin
JOIN brand b ON p.brand_id = b.brand_id
JOIN color c ON r.color_label = c.color_label
WHERE NOT r.is_synthetic
GROUP BY b.name, c.color_family
HAVING COUNT(*) >= 30
ORDER BY b.name, negative_review_pct DESC;