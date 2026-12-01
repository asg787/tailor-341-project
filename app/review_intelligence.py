import streamlit as st
import pandas as pd
import plotly.express as px


def render_review_intelligence(
    load_data,
    page_header,
    insight,
    show_chart,
    show_table
):
    OLIVE = "#526B54"
    SAGE = "#A3B39D"
    CLAY = "#BC917C"
    STONE = "#EAE9E1"

    page_header(
        "ANALYTICS / AI INTELLIGENCE",
        "Review intelligence",
        "Explore customer experiences beyond star ratings "
        "through structured AI-extracted review insights."
    )

    # Check that the extraction schema exists
    schema = load_data("""
        SELECT to_regclass(
            'public.extraction_run'
        ) IS NOT NULL AS available;
    """)

    if not bool(schema.iloc[0]["available"]):
        st.info("The extraction schema has not been installed.")
        return

    # Available completed model runs
    runs = load_data("""
        SELECT
            er.run_id,
            er.model,
            er.prompt_version,
            COUNT(e.review_id) AS processed
        FROM extraction_run er
        JOIN extraction e
            ON er.run_id = e.run_id
        WHERE er.source = 'llm'
            AND er.run_id = 7
            AND er.model <> 'fake'
            AND er.finished_at IS NOT NULL
        GROUP BY
            er.run_id,
            er.model,
            er.prompt_version
        ORDER BY processed DESC, er.run_id DESC;
    """)

    if runs.empty:
        st.info("No completed model runs are available.")
        return

    run_options = {
        int(row.run_id):
            f"{row.model} | {row.prompt_version} "
            f"| {row.processed:,} reviews "
            f"| Run {row.run_id}"
        for row in runs.itertuples(index=False)
    }

    run_id = st.selectbox(
        "Extraction model and prompt version",
        options=list(run_options),
        format_func=lambda x: run_options[x]
    )

    params = (run_id,)

    # Extraction summary
    summary = load_data("""
        SELECT
            COUNT(*) AS processed,
            COUNT(*) FILTER (
                WHERE EXISTS (
                    SELECT 1
                    FROM quarantine q
                    WHERE q.run_id = e.run_id
                        AND q.review_id = e.review_id
                )
            ) AS quarantined
        FROM extraction e
        WHERE e.run_id = %s;
    """, params)

    processed = int(summary.iloc[0]["processed"])
    quarantined = int(summary.iloc[0]["quarantined"])
    passed = processed - quarantined

    pass_rate = (
        100 * passed / processed
        if processed else 0
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Processed Reviews", f"{processed:,}")
    col2.metric("Passed Validation", f"{passed:,}")
    col3.metric("Quarantined", f"{quarantined:,}")
    col4.metric("Validation Pass Rate", f"{pass_rate:.2f}%")

    st.caption(
        "Validation metrics describe the selected extraction "
        "run. Passing database validation does not establish "
        "model accuracy. Customer analytics below exclude "
        "synthetic reviews."
    )

    st.divider()

    # 01 / Aspect sentiment
    st.subheader("01 / Aspect sentiment")

    st.caption(
        "Identify the product characteristics customers "
        "discuss and their sentiment toward each aspect."
    )

    aspects = load_data("""
        SELECT
            aspect_code AS aspect,
            COUNT(*) AS total_mentions,
            COUNT(*) FILTER (
                WHERE sentiment = 1
            ) AS positive,
            COUNT(*) FILTER (
                WHERE sentiment = 0
            ) AS neutral,
            COUNT(*) FILTER (
                WHERE sentiment = -1
            ) AS negative,
            ROUND(
                100.0 * COUNT(*) FILTER (
                    WHERE sentiment = -1
                ) / COUNT(*), 2
            ) AS negative_pct
        FROM review_aspect
        JOIN review USING (review_id)
        WHERE run_id = %s
            AND NOT is_synthetic
        GROUP BY aspect_code
        ORDER BY total_mentions DESC;
    """, params)

    if not aspects.empty:

        sentiment_data = aspects.melt(
            id_vars=["aspect", "total_mentions"],
            value_vars=["positive", "neutral", "negative"],
            var_name="sentiment",
            value_name="mentions"
        )

        sentiment_data["aspect"] = (
            sentiment_data["aspect"].str.title()
        )

        sentiment_data["sentiment"] = (
            sentiment_data["sentiment"].str.title()
        )

        fig = px.bar(
            sentiment_data,
            x="mentions",
            y="aspect",
            color="sentiment",
            orientation="h",
            barmode="stack",
            color_discrete_map={
                "Positive": OLIVE,
                "Neutral": STONE,
                "Negative": CLAY
            },
            category_orders={
                "sentiment": [
                    "Positive", "Neutral", "Negative"
                ]
            },
            labels={
                "mentions": "Aspect Mentions",
                "aspect": "Aspect",
                "sentiment": "Sentiment"
            },
            title="Customer Sentiment by Aspect"
        )

        fig.update_yaxes(autorange="reversed")

        show_chart(fig, 420)

        top = aspects.iloc[0]

        insight(
            f"{top['aspect'].title()} is the most discussed "
            f"aspect in this extraction run, with "
            f"{int(top['total_mentions']):,} mentions. "
            f"{float(top['negative_pct']):.1f}% of these "
            "mentions express negative sentiment."
        )

        with st.expander("View aspect statistics"):
            show_table(aspects)

    else:
        st.info("No validated aspect records are available.")

    st.divider()

    # 02 / Customer complaints
    st.subheader("02 / Customer complaints")

    st.caption(
        "Identify specific recurring problems extracted "
        "from customer review text."
    )

    complaints = load_data("""
        SELECT
            issue_code,
            aspect_code,
            COUNT(*) AS complaint_count
        FROM review_issue
        JOIN review USING (review_id)
        WHERE run_id = %s
            AND NOT is_synthetic
        GROUP BY issue_code, aspect_code
        ORDER BY complaint_count DESC, issue_code;
    """, params)

    if not complaints.empty:

        complaint_chart = complaints.head(10).copy()

        complaint_chart["issue"] = (
            complaint_chart["issue_code"]
            .str.replace("_", " ", regex=False)
            .str.capitalize()
        )

        fig = px.bar(
            complaint_chart,
            x="complaint_count",
            y="issue",
            orientation="h",
            color_discrete_sequence=[OLIVE],
            text="complaint_count",
            labels={
                "complaint_count": "Issue Mentions",
                "issue": "Customer Complaint"
            },
            title="Most Common Customer Complaints"
        )

        fig.update_yaxes(autorange="reversed")
        fig.update_traces(textposition="outside")

        show_chart(fig, 450)

        top = complaint_chart.iloc[0]

        insight(
            f"{top['issue']} is the most frequently "
            f"identified issue, with "
            f"{int(top['complaint_count'])} mentions "
            "in the selected extraction run."
        )

        with st.expander("View all complaint categories"):
            show_table(complaints)

    else:
        st.info("No validated complaint records are available.")

    st.divider()

    # 03 / Brand comparison
    st.subheader("03 / Brand comparison")

    st.caption(
        "Compare the percentage of validated, non-synthetic "
        "reviews containing at least one extracted issue."
    )

    brands = load_data("""
        WITH eligible AS (
            SELECT
                e.run_id,
                e.review_id,
                b.name AS brand
            FROM extraction e
            JOIN review r
                ON e.review_id = r.review_id
            JOIN product p
                ON r.asin = p.asin
            JOIN brand b
                ON p.brand_id = b.brand_id
            WHERE e.run_id = %s
                AND NOT r.is_synthetic
                AND NOT EXISTS (
                    SELECT 1
                    FROM quarantine q
                    WHERE q.run_id = e.run_id
                        AND q.review_id = e.review_id
                )
        ),
        review_flags AS (
            SELECT
                el.brand,
                EXISTS (
                    SELECT 1
                    FROM review_issue ri
                    WHERE ri.run_id = el.run_id
                        AND ri.review_id = el.review_id
                ) AS has_issue
            FROM eligible el
        )
        SELECT
            brand,
            COUNT(*) AS analyzed_reviews,
            COUNT(*) FILTER (
                WHERE has_issue
            ) AS reviews_with_issues,
            ROUND(
                100.0 * COUNT(*) FILTER (
                    WHERE has_issue
                ) / COUNT(*), 2
            ) AS complaint_pct
        FROM review_flags
        GROUP BY brand
        ORDER BY complaint_pct DESC, brand;
    """, params)

    if not brands.empty:

        minimum_reviews = st.slider(
            "Minimum analyzed reviews per brand",
            min_value=1,
            max_value=max(
                2, int(brands["analyzed_reviews"].max())
            ),
            value=min(
                5, int(brands["analyzed_reviews"].max())
            )
        )

        filtered = brands[
            brands["analyzed_reviews"] >= minimum_reviews
        ].copy()

        if not filtered.empty:

            filtered["complaint_pct"] = (
                filtered["complaint_pct"].astype(float)
            )

            fig = px.bar(
                filtered,
                x="complaint_pct",
                y="brand",
                orientation="h",
                color_discrete_sequence=[SAGE],
                hover_data=[
                    "analyzed_reviews",
                    "reviews_with_issues"
                ],
                labels={
                    "complaint_pct": "Reviews With Issues (%)",
                    "brand": "Brand"
                },
                title="Complaint Rate by Brand"
            )

            fig.update_yaxes(autorange="reversed")
            fig.update_xaxes(range=[0, 100])

            show_chart(fig, 450)
            show_table(filtered)

        else:
            st.info("No brands meet the selected threshold.")

    st.caption(
        "Brand comparisons reflect only the selected "
        "extraction sample, not the full review dataset. "
        "Small sample sizes can produce unstable rates."
    )

    st.divider()

    # 04 / Hidden problems
    st.subheader("04 / Hidden problems")

    st.caption(
        "Find negative aspect-level experiences that "
        "appear within otherwise highly rated reviews."
    )

    hidden = load_data("""
        SELECT
            r.review_id,
            b.name AS brand,
            r.rating,
            ra.aspect_code AS aspect,
            ra.evidence
        FROM review_aspect ra
        JOIN review r
            ON ra.review_id = r.review_id
        JOIN product p
            ON r.asin = p.asin
        JOIN brand b
            ON p.brand_id = b.brand_id
        WHERE ra.run_id = %s
            AND r.rating >= 4
            AND ra.sentiment = -1
            AND NOT r.is_synthetic
        ORDER BY
            r.rating DESC,
            r.review_id,
            ra.aspect_code;
    """, params)

    if not hidden.empty:

        st.metric(
            "Highly Rated Reviews With Negative Aspects",
            f"{hidden['review_id'].nunique():,}"
        )

        show_table(hidden.head(25))

        insight(
            "High overall ratings do not necessarily "
            "indicate satisfaction with every product "
            "characteristic. Aspect-level analysis reveals "
            "problems that star ratings alone can overlook."
        )

    else:
        st.info("No hidden negative aspects were identified.")

    st.divider()

    # 05 / Review evidence explorer
    st.subheader("05 / Review evidence explorer")

    st.caption(
        "Trace extracted complaints back to their "
        "original customer reviews."
    )

    evidence = load_data("""
        SELECT
            r.review_id,
            b.name AS brand,
            r.rating,
            ri.issue_code,
            ri.evidence
        FROM review_issue ri
        JOIN review r
            ON ri.review_id = r.review_id
        JOIN product p
            ON r.asin = p.asin
        JOIN brand b
            ON p.brand_id = b.brand_id
        WHERE ri.run_id = %s
            AND NOT r.is_synthetic
        ORDER BY b.name, r.review_id, ri.issue_code;
    """, params)

    if not evidence.empty:

        col1, col2 = st.columns(2)

        selected_brand = col1.selectbox(
            "Filter by brand",
            ["All brands"] +
            sorted(evidence["brand"].unique().tolist())
        )

        selected_issue = col2.selectbox(
            "Filter by complaint",
            ["All complaints"] +
            sorted(evidence["issue_code"].unique().tolist())
        )

        results = evidence.copy()

        if selected_brand != "All brands":
            results = results[
                results["brand"] == selected_brand
            ]

        if selected_issue != "All complaints":
            results = results[
                results["issue_code"] == selected_issue
            ]

        st.caption(f"{len(results):,} matching issue records")

        show_table(results)

        if not results.empty:

            selected_review = st.selectbox(
                "Inspect original review",
                sorted(
                    int(x)
                    for x in results["review_id"].unique()
                )
            )

            original = load_data("""
                SELECT title, body, rating, reviewed_on
                FROM review
                WHERE review_id = %s;
            """, (selected_review,))

            if not original.empty:

                row = original.iloc[0]

                with st.expander(
                    "Original customer review",
                    expanded=True
                ):
                    st.write(row["title"])
                    st.caption(
                        f"Rating: {row['rating']}/5 | "
                        f"Date: {row['reviewed_on']}"
                    )
                    st.text(str(row["body"] or ""))

    else:
        st.info("No complaint evidence is available.")

    st.divider()

    # 06 / Extraction validation
    st.subheader("06 / Extraction validation")

    st.caption(
        "Inspect why extracted results were rejected "
        "by the PostgreSQL validation trigger."
    )

    reasons = load_data("""
        SELECT
            reason,
            COUNT(*) AS occurrences
        FROM quarantine
        WHERE run_id = %s
        GROUP BY reason
        ORDER BY occurrences DESC;
    """, params)

    if not reasons.empty:

        reasons["validation_reason"] = (
            reasons["reason"]
            .str.replace("_", " ", regex=False)
            .str.capitalize()
        )

        fig = px.bar(
            reasons,
            x="occurrences",
            y="validation_reason",
            orientation="h",
            color_discrete_sequence=[CLAY],
            text="occurrences",
            labels={
                "occurrences": "Occurrences",
                "validation_reason": "Quarantine Reason"
            },
            title="Reasons for Rejected Extractions"
        )

        fig.update_yaxes(autorange="reversed")
        fig.update_traces(textposition="outside")

        show_chart(fig, 300)

        show_table(reasons[["reason", "occurrences"]])

    else:
        st.success(
            "No quarantined extractions in this run."
        )

    insight(
        "Database constraints and validation triggers "
        "prevent rejected extraction results from "
        "entering the analytical fact tables."
    )

    st.caption(
        "Quarantine counts measure validation failures, "
        "not semantic extraction accuracy. Accuracy must "
        "be evaluated separately against human labels."
    )