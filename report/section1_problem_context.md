## 1. Problem and Application Context

### 1.1 The Problem

A marketing manager at a clothing brand opens the dashboard and sees a 3.8-star average. The number says customers are unhappy, but not why. Is the fabric thin? Do the photos make navy look black? Does the XL run small? Are half of the five-star reviews fake? The answers sit in thousands of reviews that nobody has time to read, so decisions are made on instinct and the same returns keep happening.

Every brand that sells online has this problem, for four reasons:

1. **Star ratings hide the reason.** A low rating can come from sizing, quality, misleading photos or late delivery. Each needs a different fix from a different team.
2. **Reading does not scale, and keywords miss how people write.** An analyst can read hundreds of reviews, not hundreds of thousands. "Had to size up," "snug in the shoulders" and "order one bigger" all mean *runs small* but share no keyword.
3. **AI can read at scale, but its output cannot be trusted as-is.** A language model may invent categories, misattribute a complaint, quote text that is not in the review, or answer differently when the prompt changes.
4. **Not every review is genuine.** Copied reviews, bursts of five-star ratings and bot accounts inflate ratings, and every insight computed over them inherits the distortion.

### 1.2 Our Solution: Tailor

**Tailor** (*your reviews, measured*) reads every review the way a careful analyst would and turns customer feedback into checked answers to the three decisions marketing makes every week: **what to fix, what to say, and what to trust.** Answers take forms such as:

- "Your XL runs small: most fit complaints come from XL buyers."
- "'Color differs from photo' is rising for navy this quarter."
- "Some of this product's five-star reviews look suspicious. Without them, its rating drops."

Every answer links to the review quotes behind it, so no one has to take the AI's word for it.

**Why "Tailor."** A tailor measures, finds where something does not fit, and fixes it, which is what the system does with customer feedback. The name also states the business value: brands use it to tailor their products, listings and campaigns to what customers actually say. It is not tied to one company ("tailored insights" applies to any brand's reviews) and it reads naturally in a demo: "Tailor found that your XL runs small." The workflow follows the same metaphor: **Measure** what customers say, find where the product does not **Fit**, decide what to **Alter** first, and **Check the seams** to see which reviews can be trusted (Section 1.4).

A relational database (PostgreSQL) is the core of the system and does four jobs:

1. **Structure.** An LLM extracts facts from each review: the aspect discussed (fit, quality, color, material, accuracy, value, shipping), the sentiment, the specific issue (for example *runs small*) and a supporting quote. Facts are stored in normalized tables and analyzed with SQL.
2. **Validation.** Constraints and a trigger check every fact before it is accepted: the issue must exist in the approved list and belong to its aspect, and the quote must appear in the review. Failing output goes to a quarantine table with the reason, never to the tables the dashboard reads.
3. **Provenance.** Every fact records the model, prompt version and run that produced it, so any number can be traced to its source reviews and reproduced, and prompt versions can be compared.
4. **Trust.** SQL rules flag likely fake reviews (copied text, rating bursts, bot-like reviewer behavior, ratings that contradict the text), and every insight can be reported with and without them.

### 1.3 Built to Plug Into Any Brand

Reviews look the same everywhere: a product, a rating, a date and text. Tailor needs only those fields plus a brand. Optional fields such as reviewer, verified purchase, size, color and price unlock more analysis. The list of aspects and issues is **stored as data, not code**, so a footwear or skincare brand loads its own list while the pipeline, validation and queries stay unchanged. We demonstrate Tailor on Amazon clothing reviews from 17 brands; the design is not specific to them.

### 1.4 Users and Use Cases

Users are brand and marketing managers, e-commerce merchandisers, product teams, customer-experience teams and the analysts who must verify an insight before it is acted on. The use cases follow a tailor's workflow:

- **Measure: what customers say.** What do satisfied customers praise, in their own words (for product pages and ads)? What do customers wish a product had?
- **Fit: what is wrong, and where.** Does a product run small or large, and in which sizes? Which products and colors are "not as pictured"? Which complaints concern shipping or the seller rather than the product? Which competitor brands do reviewers mention, and how do we compare?
- **Alter: what to fix first.** Which issues lower each product's rating the most? Which complaint types are rising this quarter? Which highly rated products hide a growing problem?
- **Check the seams: what to trust.** How much of a rating comes from suspicious reviews, and what is it without them? What evidence, model and prompt version stand behind each number?

### 1.5 Objectives

1. **Extraction quality:** measure how accurately the LLM extracts aspects, sentiment and issues against 200 hand-labeled reviews, and compare two prompt versions.
2. **Data integrity:** no invalid AI output reaches the analysis tables; report what share is rejected and why.
3. **Traceability:** every stored fact links to its review, quote, model and prompt version.
4. **Review trust:** detect deliberately inserted fake reviews and report how filtering them changes results.
5. **Performance:** answer the core dashboard questions interactively over 300,669 reviews, using workload-driven indexes and materialized views measured with `EXPLAIN ANALYZE`.
