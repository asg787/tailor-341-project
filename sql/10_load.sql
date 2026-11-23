-- Load the cleaned CSVs. Run from the PROJECT FOLDER (paths are relative to it):
--     psql -d tailor -f sql/10_load.sql
-- One transaction: if any row violates a constraint, nothing is committed.
-- Run on empty tables; to start over, drop and recreate the database.

\set ON_ERROR_STOP on

BEGIN;
\copy brand_group (group_id, name) FROM 'data/clean/brand_group.csv' WITH (FORMAT csv, HEADER true)
\copy brand (brand_id, name, name_key, group_id) FROM 'data/clean/brand.csv' WITH (FORMAT csv, HEADER true)
\copy category (category_id, parent_id, name, depth) FROM 'data/clean/category.csv' WITH (FORMAT csv, HEADER true)
\copy product (asin, brand_id, category_id, title, price_usd, features) FROM 'data/clean/product.csv' WITH (FORMAT csv, HEADER true)
\copy size (size_label, standard_size, size_system) FROM 'data/clean/size.csv' WITH (FORMAT csv, HEADER true)
\copy color (color_label, color_family) FROM 'data/clean/color.csv' WITH (FORMAT csv, HEADER true)
-- FORCE_NOT_NULL: an empty review title is '' (allowed), not NULL.
\copy review (review_id, asin, reviewer_id, rating, title, body, reviewed_on, verified, helpful_votes, size_label, color_label, has_photo) FROM 'data/clean/review.csv' WITH (FORMAT csv, HEADER true, FORCE_NOT_NULL (title))
COMMIT;

-- Fresh planner statistics so EXPLAIN ANALYZE numbers are realistic.
ANALYZE;
