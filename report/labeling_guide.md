# Tailor hand-labeling guide

We hand-label 200 reviews so we can measure how accurate the LLM is. Your labels are the "correct answers," so follow these rules exactly, even where you would personally judge a review differently. The LLM gets the same rules (prompt v1), so we are testing it on the same task we do ourselves.

Time: about 1 to 1.5 hours for your 67 reviews.

## How to label

1. Open your file (`labels_<name>.csv`) in Google Sheets or Excel. Each review appears once with its title and body.
2. For each **aspect the review clearly talks about**, fill one row:
   - `aspect`: one code from the list below
   - `sentiment`: `-1` negative, `0` mixed or neutral, `1` positive, for that aspect only
   - `evidence`: copy and paste 3 to 15 words **exactly** from the title or body. Don't retype, fix spelling or join separate sentences.
   - `issue` and `issue_evidence`: only if a specific problem from the issue list is stated (otherwise leave blank)
3. A review that talks about **two aspects** needs two rows. Copy the row, keep the same `review_id`, and fill in the second aspect.
4. An aspect with **two issues** also needs two rows: same aspect, sentiment and evidence, with a different issue on each.
5. A review that talks about **none** of the aspects: leave `aspect` blank. That's a real answer, not a skipped review.
6. Don't change `review_id`, `title` or `body`. Export as CSV when done and send it to Ninjin.

## Aspects

| Code | Use it when the review talks about... | Not this |
|---|---|---|
| `fit` | size, fit, length, tightness, how it sits on the body | "looks great on me" (that's general praise, so no aspect) |
| `quality` | how well it's made, durability, stitching, breaking | fabric feel (use `material`) |
| `color` | the color itself, or how it looks compared with the photo | general "it's pretty" |
| `material` | fabric, softness, thickness, comfort, warmth, feel | |
| `accuracy` | whether it matches the listing or photos (style, details, authenticity) | color mismatch (use `color`) |
| `value` | price, worth the money, cheap, expensive | |
| `shipping` | delivery, packaging, seller, wrong item sent | |

## Issues (each belongs to exactly one aspect)

| Aspect | Issue code | Use it when the reviewer says... |
|---|---|---|
| fit | `runs_small` | too small or tight for the size ordered ("XL fits like a M") |
| fit | `runs_large` | too big, loose or stretches out for the size ordered |
| fit | `inconsistent_sizing` | doesn't match the size chart, or sizes vary between items or colors |
| quality | `poor_stitching` | bad seams, loose threads, stitching came apart |
| quality | `wore_out_quickly` | holes, pilling or breaking after little use or washing |
| quality | `defective_on_arrival` | broken, damaged or stained when it arrived |
| color | `color_differs_from_photo` | the color is different from the picture |
| color | `faded_or_bled` | the color faded or ran in the wash |
| material | `thin_or_see_through` | thinner or more see-through than expected |
| material | `uncomfortable_fabric` | itchy, scratchy, stiff, hot or uncomfortable |
| material | `shrank` | shrank after washing |
| accuracy | `not_as_described` | style, length or details differ from the listing |
| accuracy | `not_authentic` | seems fake or counterfeit |
| value | `overpriced` | not worth the price |
| shipping | `late_or_lost` | arrived late or never arrived |
| shipping | `wrong_item` | the wrong item, size or color was sent |

## Rules for hard cases

- **Only what's stated.** "Ordered a size up" alone isn't `runs_small`. It needs a complaint like "runs small" or "too tight." Don't guess what the reviewer meant.
- **Vague praise isn't an aspect.** "Love it!", "looks nice on her" and "has me covered" get no aspect.
- **Sentiment is per aspect.** "Great fabric but way too small" gives `material` 1 and `fit` -1 (`runs_small`).
- **Mixed within one aspect is 0.** "Soft but a bit thin" gives `material` 0, with issue `thin_or_see_through`.
- **Issues usually mean negative sentiment.** A positive aspect normally has no issue.
- **The issue must match its aspect.** If something fits no code in the table, label the aspect with no issue.
- **Evidence must be findable.** Your quote must appear word for word in the review, or the database will reject it (just like it rejects the LLM's).

## Example

Review: *"Super soft but the XL fits like a medium. Color is exactly like the picture."*

| review_id | aspect | sentiment | evidence | issue | issue_evidence |
|---|---|---|---|---|---|
| 123 | material | 1 | Super soft | | |
| 123 | fit | -1 | the XL fits like a medium | runs_small | the XL fits like a medium |
| 123 | color | 1 | Color is exactly like the picture | | |
