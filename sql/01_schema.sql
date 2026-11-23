-- Tailor: core schema (catalog + reviews + issue taxonomy)
-- Run once on an empty database:  psql -d tailor -f sql/01_schema.sql
-- Requires PostgreSQL 15+ (UNIQUE NULLS NOT DISTINCT).
--
-- Functional dependencies (Section 3):
--   brand_group: group_id -> name;           name -> group_id
--   brand:       brand_id -> name, name_key, group_id;   name_key -> brand_id
--   category:    category_id -> parent_id, name, depth; (parent_id, name) -> category_id
--   product:     asin -> brand_id, category_id, title, price_usd, features
--   review:      review_id -> all columns;   (reviewer_id, asin, reviewed_on) -> review_id
--   aspect:      aspect_code -> label
--   issue:       issue_code -> aspect_code, label
-- Every determinant is a key, so each table is in BCNF.
--
-- Indexes: only those created by PRIMARY KEY / UNIQUE. Foreign-key columns
-- (brand.group_id, product.brand_id, product.category_id, review.asin) are
-- deliberately NOT indexed: that is the baseline for the physical-design experiments.

CREATE TABLE brand_group (
    group_id  SMALLINT PRIMARY KEY,
    name      TEXT NOT NULL UNIQUE
);

CREATE TABLE brand (
    brand_id  SMALLINT PRIMARY KEY,
    name      TEXT NOT NULL CHECK (btrim(name) <> ''),
    name_key  TEXT NOT NULL UNIQUE,          -- lower-cased name used to merge spellings
    group_id  SMALLINT NOT NULL REFERENCES brand_group (group_id)
);

-- Category breadcrumb as a tree: Clothing, Shoes & Jewelry > Women > Clothing > Dresses > ...
CREATE TABLE category (
    category_id  INTEGER PRIMARY KEY,
    parent_id    INTEGER REFERENCES category (category_id),
    name         TEXT NOT NULL,
    depth        SMALLINT NOT NULL CHECK (depth >= 1),
    CHECK ((depth = 1) = (parent_id IS NULL)),
    UNIQUE NULLS NOT DISTINCT (parent_id, name)
);

CREATE TABLE product (
    asin         VARCHAR(10) PRIMARY KEY,
    brand_id     SMALLINT NOT NULL REFERENCES brand (brand_id),
    category_id  INTEGER NOT NULL REFERENCES category (category_id),
    title        TEXT NOT NULL CHECK (btrim(title) <> ''),
    price_usd    NUMERIC(8, 2) CHECK (price_usd > 0),         -- NULL = not listed
    -- Listing bullet points (material, fit claims, care), e.g. ["100% Tactel nylon", "RELAXED FIT: ..."].
    -- Kept as a JSONB array: read-only, varies in length, and only ever searched as a whole
    -- (e.g. features @> '["100% Cotton"]' or text search), so a separate table adds joins without benefit.
    features     JSONB NOT NULL DEFAULT '[]'::jsonb CHECK (jsonb_typeof(features) = 'array')
);

CREATE TABLE review (
    review_id      BIGINT PRIMARY KEY,
    asin           VARCHAR(10) NOT NULL REFERENCES product (asin),
    reviewer_id    VARCHAR(32) NOT NULL,                      -- pseudonymous Amazon reviewer id
    rating         SMALLINT NOT NULL CHECK (rating BETWEEN 1 AND 5),
    title          TEXT NOT NULL DEFAULT '',
    body           TEXT NOT NULL CHECK (btrim(body) <> ''),
    reviewed_on    DATE NOT NULL CHECK (reviewed_on BETWEEN DATE '2014-01-01' AND DATE '2018-12-31'),
    verified       BOOLEAN NOT NULL,
    helpful_votes  INTEGER NOT NULL DEFAULT 0 CHECK (helpful_votes >= 0),
    size_label     TEXT,                                      -- size bought, NULL = not recorded
    color_label    TEXT,                                      -- color bought, NULL = not recorded
    has_photo      BOOLEAN NOT NULL DEFAULT false,
    CONSTRAINT review_natural_key UNIQUE (reviewer_id, asin, reviewed_on)
);

-- Issue taxonomy: stored as data so any company can load its own list.
CREATE TABLE aspect (
    aspect_code  VARCHAR(20) PRIMARY KEY,
    label        TEXT NOT NULL
);

CREATE TABLE issue (
    issue_code   VARCHAR(40) PRIMARY KEY,
    aspect_code  VARCHAR(20) NOT NULL REFERENCES aspect (aspect_code),
    label        TEXT NOT NULL,
    UNIQUE (issue_code, aspect_code)   -- target of a composite FK so an issue is only stored under its own aspect
);
