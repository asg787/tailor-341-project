# Indexing Experiment — Initial Results

## Objective

Evaluate how different index configurations affect the performance of retrieving reviews for a specific product within a given date range.

## Experimental Setup

- Database: PostgreSQL 16
- Dataset: 300,669 reviews
- Target product: B006SRTFGY
- Date range: January 1, 2017 through December 31, 2017
- Synthetic reviews excluded
- Matching reviews: 809
- Each experimental index was tested separately.

## Results

| Configuration | Execution Time (ms) | Speedup | Index Size |
|---|---:|---:|---:|
| Baseline | 15.053 | 1.00x | N/A |
| Composite (asin, reviewed_on) | 0.203 | 74.15x | 8128 kB |
| Composite (reviewed_on, asin) | 2.304 | 6.53x | 8128 kB |
| Partial covering index | 0.134 | 112.34x | 14 MB |

## Observations

The baseline used a parallel sequential scan because there was no dedicated index supporting the product and date filters.

The ASIN-first composite index performed better than the date-first composite index because the query uses an equality condition on ASIN and a range condition on the review date.

The partial covering index achieved the lowest execution time. PostgreSQL used an index-only scan with zero heap fetches, allowing the query to retrieve all required attributes directly from the index.

The covering index reduced execution time by approximately 99.11% compared to the baseline, although it required more storage than either composite index.

## Preliminary Conclusion

The partial covering index is the strongest candidate for product-level review retrieval based on the initial measurements. Additional repeated measurements and insertion-overhead experiments are needed before making a final physical design decision.