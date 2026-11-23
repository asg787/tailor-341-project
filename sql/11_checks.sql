-- Sanity checks after loading:  psql -d tailor -f sql/11_checks.sql

\echo '== Row counts'
SELECT 'brand_group' AS tbl, count(*) FROM brand_group
UNION ALL SELECT 'brand', count(*) FROM brand
UNION ALL SELECT 'category', count(*) FROM category
UNION ALL SELECT 'product', count(*) FROM product
UNION ALL SELECT 'review', count(*) FROM review
UNION ALL SELECT 'aspect', count(*) FROM aspect
UNION ALL SELECT 'issue', count(*) FROM issue;

\echo '== Reviews per brand group'
SELECT g.name AS brand_group, count(*) AS reviews, round(avg(r.rating), 2) AS avg_rating,
       round(100.0 * avg((r.rating <= 2)::int), 1) AS pct_1_2_star
FROM review r
JOIN product p ON p.asin = r.asin
JOIN brand b ON b.brand_id = p.brand_id
JOIN brand_group g ON g.group_id = b.group_id
GROUP BY g.name ORDER BY reviews DESC;

\echo '== Review date range'
SELECT min(reviewed_on) AS first_review, max(reviewed_on) AS last_review FROM review;

\echo '== Data quality'
SELECT round(100.0 * avg((size_label IS NOT NULL)::int), 1)  AS pct_with_size,
       round(100.0 * avg((color_label IS NOT NULL)::int), 1) AS pct_with_color,
       round(100.0 * avg(verified::int), 1)                   AS pct_verified,
       round(100.0 * avg(has_photo::int), 1)                  AS pct_with_photo,
       round(avg(length(body)))                               AS avg_review_chars
FROM review;
SELECT round(100.0 * avg((price_usd IS NOT NULL)::int), 1)          AS pct_products_with_price,
       round(100.0 * avg((jsonb_array_length(features) > 0)::int), 1) AS pct_products_with_bullets
FROM product;

\echo '== Most common sizes'
SELECT size_label, count(*) FROM review WHERE size_label IS NOT NULL
GROUP BY size_label ORDER BY count(*) DESC LIMIT 12;

\echo '== Table sizes (incl. indexes)'
SELECT relname AS tbl, pg_size_pretty(pg_total_relation_size(oid)) AS size
FROM pg_class WHERE relname IN ('brand', 'category', 'product', 'review') ORDER BY relname;
