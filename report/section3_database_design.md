## 3. Database Design

### 3.1 Overview

Figure 1 shows the full schema. It has three parts that work as one system:

1. **Catalog and reviews** (built, Section 2): `brand_group`, `brand`, `category`, `product`, `review`, and the lookup tables `size` and `color`.
2. **Issue taxonomy:** `aspect` and `issue`, the only codes the LLM is allowed to use. Because the taxonomy is stored as data, another company can load its own list without changing the schema.
3. **Extraction and provenance** (Section 6): `extraction_run`, `extraction`, `review_aspect`, `review_issue` and `quarantine`, which store what the LLM extracted, which model and prompt produced it, and what was rejected.

*Figure 1: ER diagram (`report/er_diagram.png`).*

The main relationships are: a brand group has many brands; a brand has many products; a category has many sub-categories and products; a product has many reviews; a review has at most one purchased size and color; an aspect has many issues; and each extraction run produces at most one extraction per review, which in turn yields validated aspects and issues or quarantine records.

### 3.2 Relations and Keys

Primary keys are in **bold**; candidate keys and foreign keys are listed after each relation.

- **brand_group**(**group_id**, name). Candidate key: name.
- **brand**(**brand_id**, name, name_key, group_id). Candidate keys: name, name_key. FK: group_id → brand_group.
- **category**(**category_id**, parent_id, name, depth). Candidate key: (parent_id, name). FK: parent_id → category (self-reference forming the category tree).
- **product**(**asin**, brand_id, category_id, title, price_usd, features). FKs: brand_id → brand, category_id → category.
- **size**(**size_label**, standard_size, size_system) and **color**(**color_label**, color_family).
- **review**(**review_id**, asin, reviewer_id, rating, title, body, reviewed_on, verified, helpful_votes, size_label, color_label, has_photo, is_synthetic). Candidate key: (reviewer_id, asin, reviewed_on). FKs: asin → product, size_label → size, color_label → color.
- **aspect**(**aspect_code**, label) and **issue**(**issue_code**, aspect_code, label). Candidate key of issue: (issue_code, aspect_code), declared UNIQUE so it can be the target of a composite foreign key. FK: aspect_code → aspect.
- **extraction_run**(**run_id**, source, model, prompt_version, instructions, labeler, started_at, finished_at).
- **extraction**(**run_id, review_id**, raw, input_tokens, output_tokens, latency_ms, created_at). FKs: run_id → extraction_run, review_id → review.
- **review_aspect**(**run_id, review_id, aspect_code**, sentiment, evidence). FKs: (run_id, review_id) → extraction, aspect_code → aspect.
- **review_issue**(**run_id, review_id, issue_code**, aspect_code, evidence). FKs: (run_id, review_id, aspect_code) → review_aspect, (issue_code, aspect_code) → issue.
- **quarantine**(**run_id, review_id, reason**, detail). FK: (run_id, review_id) → extraction.

### 3.3 Integrity Constraints

- **Domain constraints:** rating between 1 and 5; price positive or NULL; helpful votes non-negative; review dates within 2014–2018; sentiment in {−1, 0, +1}; standard sizes, size systems and color families restricted to fixed lists; `features` must be a JSON array; titles and review text must be non-empty.
- **Uniqueness:** the natural key (reviewer, product, date) prevents the same review being loaded twice; brand names and normalized brand names are unique, so spelling variants cannot become separate brands.
- **Structural rules:** a category has a parent exactly when its depth is greater than 1 (CHECK), and sibling category names are unique.
- **Taxonomy enforcement:** the composite foreign key from `review_issue(issue_code, aspect_code)` to `issue` guarantees an issue can only be recorded under the aspect it belongs to (for example, *runs_small* only under *fit*), and the foreign key to `review_aspect` guarantees an issue is only recorded for an aspect that was extracted for that review. The database, not the application, rejects inconsistent AI output.
- **Transactions:** the bulk load runs in a single transaction, so any constraint violation rolls back the whole load. The validation trigger (Section 6) writes each review's facts or its quarantine record in one transaction.

### 3.4 Functional Dependencies and Normalization

The important functional dependencies are:

- brand_id → name, name_key, group_id; name → brand_id; name_key → brand_id
- category_id → parent_id, name, depth; (parent_id, name) → category_id
- asin → brand_id, category_id, title, price_usd, features
- size_label → standard_size, size_system; color_label → color_family
- review_id → all review attributes; (reviewer_id, asin, reviewed_on) → review_id
- issue_code → aspect_code, label
- (run_id, review_id, aspect_code) → sentiment, evidence

In every core relation, each determinant is a key, so the relations are in **BCNF**. Two decisions illustrate how the dependencies shaped the design:

- **Brand groups are a separate table.** Storing the group name on each product would create the transitive dependency asin → brand_id → group, and renaming a group would mean updating thousands of rows.
- **Size and color are lookup tables.** The standard size depends on the size label, not on the review ("L (US 14)" always means L). Storing `standard_size` in `review` would create the transitive dependency review_id → size_label → standard_size, repeating it across 300,669 rows and allowing inconsistent mappings. The lookup table stores each mapping once (1,733 size labels, 7,402 color labels).

### 3.5 Deliberate Exceptions

Three choices relax normalization on purpose:

1. **`product.features` is a JSONB array** of listing bullet points, which is not atomic (1NF). The bullets vary in number, are never updated, and are only searched as a whole (for example `features @> '["100% Cotton"]'`), so a separate table would add joins without benefit.
2. **`category.depth` is stored**, although it is derivable from the parent chain (parent_id → depth). It makes level-based queries simple; consistency was verified after loading, and the tree never changes after load.
3. **`review_issue.aspect_code` is redundant**, since issue_code → aspect_code, which violates 2NF. We keep it because it is what allows the composite foreign keys above to enforce that every issue sits under its own, actually-extracted aspect. The usual update anomaly cannot occur, because the foreign key to `issue` rejects any mismatched pair.

The raw LLM response is also kept in `extraction.raw` (JSONB) next to the normalized facts. This duplication is intentional: the raw output is the audit record that shows exactly what the model returned, while the normalized tables hold only what passed validation.

The full `CREATE TABLE` definitions are in Appendix C (`sql/01_schema.sql` for the core tables).
