## 2. Dataset and Data Pipeline

### 2.1 Data Source

We use the **Amazon Review Data (2018)** released by the McAuley Lab at UC San Diego (Ni, Li & McAuley, EMNLP 2019). The data is distributed for academic research; we cite the paper as requested and do not redistribute the raw files, which our scripts download from the official source. We use two files from the **Clothing, Shoes and Jewelry** category: the complete review file (32,292,099 reviews, 3.48 GB compressed) and the product metadata file (2,685,059 products, 1.57 GB compressed).

We chose this release because it is the only public fashion review dataset that records the **size and color each reviewer purchased**, and because it includes reviewer identifiers, dates, verified-purchase flags and helpful votes, which the review-trust analysis needs. The newer 2023 release lacks purchased variants and is about 46 GB. We use the complete review file rather than the 5-core subset, which keeps only reviewers with five or more reviews and would remove most one-off and suspicious accounts.

### 2.2 Subset and Scale

Profiling the full category (Appendix A) found 556,587 Women's and Men's clothing products and 4.6 million branded reviews since 2012, far more than we can label and evaluate. We therefore kept:

- **Women's and Men's clothing only.** Shoes, jewelry, accessories, children's and novelty clothing use different sizing and complaint types.
- **17 brands in three competing groups**, chosen by review volume so that competitor comparisons are between similar products, and mixing established brands with Amazon-native labels:
  - *Activewear & Outdoor:* Columbia, Under Armour, The North Face, adidas, Nike
  - *Women's Fast Fashion:* Allegra K, Zeagoo, MUXXN, Forever, G2 Chic, ACEFAST INC
  - *Basics & Intimates:* Hanes, Warner's, David Archy, Duofold, Flexees, ExOfficio
- **Reviews from January 2014 to October 2018** (the end of the dataset); earlier years are sparse.

The resulting database holds **19,087 products in 224 categories and 300,669 reviews** (102 MB in PostgreSQL): 111,070 for Basics & Intimates, 110,492 for Women's Fast Fashion and 79,107 for Activewear & Outdoor. The LLM extraction runs on a stratified sample of these reviews (balanced by brand and star rating), of which 200 are labeled by hand as the reference set.

### 2.3 Important Attributes

- **Review:** reviewer identifier, product identifier, star rating, title, text, date (day precision), verified-purchase flag, helpful votes, purchased size (87.7% of reviews) and color (86.5%), and whether the customer posted a photo (1.9%).
- **Product:** title, brand, category path, listing bullet points such as "100% polyester" or "RELAXED FIT" (88.0% of products, stored as a JSONB array so listing claims can be compared with what reviewers say), and listed price (only 8.3% of products, so price analyses are limited to priced products).

We drop reviewer names, which are personal data that no use case needs.

### 2.4 Cleaning and Transformation

A Python script (`build_subset.py`) streams both compressed files line by line and records every rule's effect in a cleaning log (Appendix B).

1. **Product filter.** Keep products in Women's or Men's clothing whose normalized brand (case, spacing and a leading "by" removed) is one of the 17: 19,125 products. Remove 13 duplicate product records and 38 products whose title is leftover web-page code (one was 265,000 characters long): **19,087 products**.
2. **Category tree.** Amazon appends product text such as "68% Cotton/28% Polyester" or "Detachable faux fur on fixed hood" to category paths. We cut each path at the first entry that is not a Title Case category name and at five levels (1,648 paths shortened), giving a **224-node hierarchy**.
3. **Price and bullet points.** Convert text such as "$24.99" to a number; ranges and non-numeric values become NULL rather than guesses. Remove 16,365 bullet points that are shipping details ("Package Dimensions: ...") rather than product claims.
4. **Review filter.** Of 339,985 reviews of the kept products, remove 23,091 outside the time window, 356 with empty text, **15,696 duplicate copies** (Amazon shows one review on every color and size variant, so the same reviewer, day and text appears under several products) and 173 second reviews by the same reviewer of the same product on the same day: **300,669 reviews**.
5. **Transformation.** Convert Unix timestamps to dates and vote text ("1,234") to integers, and store a has-photo flag instead of image URLs. Split the purchased variant into size and color, kept exactly as bought: 1,733 distinct size labels ("L (US 14)", "Medium / US 10") and 7,402 color names ("Tnf Black", "Latte Lift"). Two lookup tables add a standard letter size (covering 70.0% of reviews; the rest are bra, numeric or one-off sizes) and a color family (79.1% of reviews).
6. **Suspicious duplicates are kept.** Identical text from *different* reviewers is not removed, because it is a fake-review signal for the trust analysis (Section 6). For the trust evaluation we also insert a small set of synthetic suspicious reviews, marked as synthetic and excluded from business insights.

### 2.5 Database Population and Reproducibility

The pipeline runs in five scripted steps:

1. `download.py` fetches the two raw files into `data/raw/`.
2. `build_subset.py` applies the rules above and writes one CSV per table plus the cleaning log. It is deterministic, so every run produces the same rows and review identifiers, which the hand labels depend on.
3. `01_schema.sql` creates the tables and constraints; `02_seed_lookups.sql` inserts the aspect and issue codes.
4. `10_load.sql` bulk-loads all CSVs with `COPY` inside **one transaction**, so a single constraint violation rolls back the entire load, then runs `ANALYZE`. The full load of 300,669 reviews takes under two seconds.
5. `11_checks.sql` reports row counts, date ranges and data-quality percentages.

The LLM pipeline then writes each raw response into the extraction tables, where a trigger validates it (Section 6). Another team can reproduce the database with the commands in the README (about 25 minutes to download and 10 minutes to build), or download our cleaned CSVs from the repository's GitHub Release; SHA-256 checksums committed in the repository confirm that every copy is byte-identical.
