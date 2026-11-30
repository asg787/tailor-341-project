# Physical Design Evaluation

## Experimental Setup

The experiments were conducted using PostgreSQL 16.16 on a MacBook Air with the cleaned Tailor dataset containing 300,669 reviews, 19,087 products, and 17 brands.

The baseline schema contained only indexes automatically created by primary key and unique constraints. Additional indexes were evaluated independently to compare query performance, storage requirements, and insertion overhead.

## Index Performance

Each index configuration was evaluated across five runs using EXPLAIN (ANALYZE, BUFFERS). Median execution times were used for comparison.

| Configuration | Mean (ms) | Median (ms) | Speedup | Reduction |
|---|---:|---:|---:|---:|
| Baseline | 14.870 | 14.460 | 1.00x | 0.00% |
| ASIN-first composite | 0.190 | 0.185 | 78.16x | 98.72% |
| Date-first composite | 2.204 | 2.096 | 6.90x | 85.50% |
| Partial covering index | 0.135 | 0.134 | 107.91x | 99.07% |

The ASIN-first index performed better than the date-first index because the query filters by a specific product before restricting the date range.

The partial covering index achieved the lowest execution time. PostgreSQL used an index-only scan with zero heap fetches, allowing the required attributes to be retrieved directly from the index during the experiment.

## Storage Requirements

| Configuration | Index Size |
|---|---:|
| ASIN-first composite | 8128 kB |
| Date-first composite | 8128 kB |
| Partial covering index | 14 MB |

The covering index required more storage but provided the best read performance for the tested product-level query.

## Insertion Overhead

| Configuration | Execution Time (ms) |
|---|---:|
| Baseline | 24.813 |
| ASIN-first composite | 44.856 |
| Date-first composite | 51.628 |
| Partial covering index | 45.876 |

Additional indexes increased insertion time because PostgreSQL must maintain the index structures whenever new records are inserted.

The covering index increased insertion time by approximately 84.89% in the initial insertion experiment.

## Materialized View

A materialized view was evaluated for the brand-level customer satisfaction summary.

| Metric | Result |
|---|---:|
| Standard query execution | 48.931 ms |
| Materialized view execution | 0.010 ms |
| Creation time | 41.516 ms |
| Refresh time | 38.941 ms |
| Storage | 16 kB |

The materialized view reduced execution time by approximately 99.98% by storing precomputed brand-level statistics rather than repeatedly joining and aggregating the underlying tables.

The main trade-off is that the materialized view must be refreshed when the underlying data changes.

## Physical Design Recommendation

The partial covering index is recommended for product-level review retrieval. The materialized view is recommended for frequently accessed brand-level dashboard summaries.

These choices prioritize read performance because Tailor is primarily an analytical system rather than a transaction-heavy application.

The insertion and materialized view results are preliminary single-run measurements. Additional trials would help establish their consistency. The measured improvements apply to the tested queries and do not necessarily represent the performance of the entire workload.
