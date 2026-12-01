import streamlit as st
import pandas as pd
import plotly.express as px

from db import run_query
from review_intelligence import render_review_intelligence


# Page configuration
st.set_page_config(
    page_title="Tailor | Review Intelligence",
    page_icon="🧵",
    layout="wide",
    initial_sidebar_state="expanded"
)


# Color palette
BACKGROUND = "#F8F7F3"
FOREST = "#28392E"
OLIVE = "#526B54"
SAGE = "#A3B39D"
CLAY = "#BC917C"
STONE = "#EAE9E1"
MUTED = "#758075"

PALETTE = [
    "#526B54",
    "#BC917C",
    "#A3B39D",
    "#8C8174",
    "#78969B",
    "#B6A17C",
    "#687B65"
]

GROUP_COLORS = {
    "Women's Fast Fashion": "#BC917C",
    "Basics & Intimates": "#A3B39D",
    "Activewear & Outdoor": "#526B54"
}

PERFORMANCE_COLORS = {
    "Baseline": "#BC917C",
    "ASIN-first composite": "#A3B39D",
    "Date-first composite": "#B6A17C",
    "Partial covering index": "#526B54"
}

LABELS = {
    "brand": "Brand",
    "brand_group": "Brand Group",
    "avg_rating": "Average Rating",
    "negative_review_pct": "Negative Reviews (%)",
    "negative_reviews": "Negative Reviews",
    "total_reviews": "Total Reviews",
    "standard_size": "Size",
    "color_family": "Color",
    "quarter": "Quarter",
    "analyzed_reviews": "Analyzed Reviews",
    "reviews_with_issues": "Reviews With Issues",
    "complaint_pct": "Complaint Rate (%)",
    "review_id": "Review ID",
    "rating": "Rating",
    "aspect": "Aspect",
    "aspect_code": "Aspect",
    "issue": "Issue",
    "issue_code": "Issue",
    "evidence": "Review Evidence",
    "sentiment": "Sentiment",
    "mentions": "Mentions",
    "positive": "Positive",
    "neutral": "Neutral",
    "negative": "Negative",
    "reason": "Quarantine Reason",
    "occurrences": "Occurrences",
    "run_id": "Run ID",
    "model": "Model",
    "prompt_version": "Prompt Version",
    "title": "Review Title",
    "body": "Review Text"
}


# Custom styling
st.markdown("""
<style>

.stApp {
    background-color: #F8F7F3;
    color: #28392E;
}

.block-container {
    padding-top: 2.8rem;
    padding-bottom: 3rem;
    max-width: 1500px;
}

[data-testid="stSidebar"] {
    background-color: #EAE9E1;
    border-right: 1px solid #DDDED5;
}

[data-testid="stSidebar"] .block-container {
    padding-top: 2rem;
}

h1, h2, h3 {
    color: #28392E !important;
    letter-spacing: -0.035em;
}

[data-testid="stMetric"] {
    background-color: #FFFFFF;
    border: 1px solid #DFE2D9;
    border-radius: 12px;
    padding: 20px;
    min-height: 120px;
}

[data-testid="stMetricLabel"] {
    color: #758075;
}

[data-testid="stMetricValue"] {
    color: #28392E;
    font-weight: 600;
    font-size: 2rem;
}

[data-testid="stDataFrame"] {
    border: 1px solid #DFE2D9;
    border-radius: 10px;
    overflow: hidden;
}

.wordmark {
    font-family: Georgia, serif;
    font-size: 48px;
    font-weight: bold;
    letter-spacing: -4px;
    color: #28392E;
    line-height: 1;
    margin-bottom: 12px;
}

.sidebar-subtitle {
    font-size: 10px;
    letter-spacing: 2px;
    color: #758075;
    font-weight: 600;
    margin-bottom: 30px;
}

.eyebrow {
    font-size: 11px;
    letter-spacing: 2px;
    font-weight: 600;
    color: #758075;
    margin-bottom: 8px;
}

.page-heading {
    font-size: 42px;
    font-weight: 600;
    letter-spacing: -2px;
    color: #28392E;
    margin-bottom: 6px;
}

.page-description {
    color: #758075;
    font-size: 15px;
    margin-bottom: 28px;
}

.insight-box {
    background-color: #E8EDE4;
    border-left: 4px solid #526B54;
    border-radius: 6px;
    padding: 18px 22px;
    margin: 16px 0 24px 0;
    color: #28392E;
}

.insight-label {
    font-size: 10px;
    letter-spacing: 1.5px;
    font-weight: 700;
    color: #526B54;
    margin-bottom: 7px;
}

.sidebar-footer {
    font-size: 12px;
    color: #758075;
    line-height: 1.8;
}

/* Sidebar navigation controls */
[data-testid="stSidebarCollapseButton"],
[data-testid="stSidebarCollapsedControl"],
[data-testid="collapsedControl"] {
    visibility: visible !important;
    opacity: 1 !important;
}

[data-testid="stSidebarCollapseButton"] button,
[data-testid="stSidebarCollapsedControl"] button,
[data-testid="collapsedControl"] button {
    color: #28392E !important;
}

@media (max-width: 1100px) {
    .block-container {
        padding-left: 1.5rem;
        padding-right: 1.5rem;
    }

    [data-testid="stHorizontalBlock"]:has(
        [data-testid="stPlotlyChart"]
    ) {
        flex-wrap: wrap !important;
    }

    [data-testid="stHorizontalBlock"]:has(
        [data-testid="stPlotlyChart"]
    ) > [data-testid="stColumn"] {
        flex: 1 1 100% !important;
        min-width: 0 !important;
        width: 100% !important;
    }
}

</style>
""", unsafe_allow_html=True)


# Sidebar
with st.sidebar:

    st.markdown(
        '<div class="wordmark">tailor.</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<div class="sidebar-subtitle">'
        'REVIEW INTELLIGENCE</div>',
        unsafe_allow_html=True
    )

    st.caption("ANALYTICS")

    page = st.radio(
        "Navigation",
        [
            "Overview",
            "Rating Trends",
            "Size Analysis",
            "Color Analysis",
            "Review Intelligence",
            "Database Performance"
        ],
        label_visibility="collapsed"
    )


# Helper functions
@st.cache_data(ttl=300)
def load_data(query, params=None):
    return run_query(query, params)


def page_header(section, title, description):

    st.markdown(
        f'<div class="eyebrow">{section}</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        f'<div class="page-heading">{title}</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        f'<div class="page-description">{description}</div>',
        unsafe_allow_html=True
    )


def insight(message):

    st.markdown(
        '<div class="insight-box">'
        '<div class="insight-label">KEY INSIGHT</div>'
        f'{message}</div>',
        unsafe_allow_html=True
    )


def style_chart(fig, height=400):

    has_legend = (
        fig.layout.showlegend is not False
        and any(trace.showlegend for trace in fig.data)
    )

    fig.update_layout(
        paper_bgcolor=BACKGROUND,
        plot_bgcolor=BACKGROUND,
        font=dict(
            family="Arial",
            size=12,
            color=FOREST
        ),
        title=dict(
            font=dict(size=17, color=FOREST),
            x=0,
            xanchor="left",
            y=0.98,
            yanchor="top"
        ),
        height=height + (65 if has_legend else 0),
        margin=dict(
            l=20,
            r=40,
            t=60,
            b=110 if has_legend else 50
        ),
        legend=dict(
            title_text="",
            orientation="h",
            yanchor="top",
            y=-0.18,
            xanchor="left",
            x=0,
            font=dict(size=11)
        ),
        hoverlabel=dict(
            bgcolor="#FFFFFF",
            font_color=FOREST
        ),
        bargap=0.25
    )

    fig.update_xaxes(
        showgrid=False,
        zeroline=False,
        linecolor="#DDDED5",
        automargin=True
    )

    fig.update_yaxes(
        gridcolor="#E3E5DD",
        zeroline=False,
        automargin=True
    )

    return fig


def show_chart(fig, height=400):

    fig = style_chart(fig, height)

    st.plotly_chart(
        fig,
        use_container_width=True,
        config={"displayModeBar": False}
    )


def show_table(data):

    display = data.rename(columns=LABELS).copy()

    column_config = {}

    # Format ratings
    for column in ["Average Rating"]:
        if column in display.columns:
            column_config[column] = (
                st.column_config.NumberColumn(
                    format="%.2f"
                )
            )

    # Format percentages
    for column in [
        "Negative Reviews (%)",
        "Complaint Rate (%)",
        "Validation Pass Rate (%)",
        "Negative Sentiment (%)"
    ]:
        if column in display.columns:
            column_config[column] = (
                st.column_config.NumberColumn(
                    format="%.2f%%"
                )
            )

    # Format counts
    for column in [
        "Total Reviews",
        "Negative Reviews",
        "Analyzed Reviews",
        "Reviews With Issues",
        "Mentions",
        "Occurrences",
        "Positive",
        "Neutral",
        "Negative"
    ]:
        if column in display.columns:
            column_config[column] = (
                st.column_config.NumberColumn(
                    format="localized"
                )
            )

    # Format quarterly dates
    if "Quarter" in display.columns:
        dates = pd.to_datetime(display["Quarter"])
        display["Quarter"] = dates.dt.to_period("Q").astype(str)

    # Format review IDs
    if "Review ID" in display.columns:
        column_config["Review ID"] = (
            st.column_config.NumberColumn(
                format="%d"
            )
        )

    # Give review evidence more space
    if "Review Evidence" in display.columns:
        column_config["Review Evidence"] = (
            st.column_config.TextColumn(
                width="large"
            )
        )

    st.dataframe(
        display,
        width="stretch",
        hide_index=True,
        column_config=column_config
    )


# =====================================================
# OVERVIEW
# =====================================================

if page == "Overview":

    page_header(
        "ANALYTICS / OVERVIEW",
        "Customer insights",
        "Understand how customers experience products "
        "across brands and categories."
    )

    stats = load_data("""
        SELECT
            COUNT(*) AS total_reviews,
            COUNT(DISTINCT asin) AS reviewed_products,
            ROUND(AVG(rating), 2) AS avg_rating
        FROM review
        WHERE NOT is_synthetic;
    """)

    brands = load_data("""
        SELECT COUNT(*) AS total_brands
        FROM brand;
    """)

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Total Reviews",
        f"{stats.iloc[0]['total_reviews']:,}"
    )

    col2.metric(
        "Reviewed Products",
        f"{stats.iloc[0]['reviewed_products']:,}"
    )

    col3.metric(
        "Brands",
        brands.iloc[0]["total_brands"]
    )

    col4.metric(
        "Average Rating",
        f"{stats.iloc[0]['avg_rating']:.2f} / 5"
    )

    st.caption("Metrics reflect the complete review dataset.")

    st.divider()

    brand_data = load_data("""
        SELECT *
        FROM mv_brand_summary
        ORDER BY negative_review_pct DESC;
    """)

    brand_data["avg_rating"] = pd.to_numeric(
        brand_data["avg_rating"]
    )

    brand_data["negative_review_pct"] = pd.to_numeric(
        brand_data["negative_review_pct"]
    )

    st.subheader("Explore the brands")

    groups = st.multiselect(
        "Brand Groups",
        brand_data["brand_group"].unique(),
        default=list(brand_data["brand_group"].unique())
    )

    filtered = brand_data[
        brand_data["brand_group"].isin(groups)
    ]

    if filtered.empty:

        st.info("Select at least one brand group.")

    else:

        highest_negative = filtered.loc[
            filtered["negative_review_pct"].idxmax()
        ]

        insight(
            f"<strong>{highest_negative['brand']}</strong> "
            f"has the highest negative review percentage "
            f"among the selected brands, at "
            f"<strong>"
            f"{highest_negative['negative_review_pct']:.2f}%"
            f"</strong>."
        )

        col1, col2 = st.columns(2)

        with col1:

            fig = px.bar(
                filtered.sort_values("avg_rating"),
                x="avg_rating",
                y="brand",
                orientation="h",
                color="brand_group",
                color_discrete_map=GROUP_COLORS,
                title="Average Rating by Brand",
                labels=LABELS,
                text_auto=".2f"
            )

            fig.update_yaxes(
                categoryorder="array",
                categoryarray=filtered.sort_values(
                    "avg_rating"
                )["brand"].tolist(),
                title_text=""
            )

            fig.update_xaxes(
                range=[0, 5.6],
                dtick=1,
                title_text="Average rating out of 5"
            )
            fig.update_traces(textposition="outside")

            show_chart(fig, 560)

        with col2:

            fig = px.bar(
                filtered.sort_values(
                    "negative_review_pct"
                ),
                x="negative_review_pct",
                y="brand",
                orientation="h",
                color="brand_group",
                color_discrete_map=GROUP_COLORS,
                title="Negative Review Percentage",
                labels=LABELS,
                text_auto=".1f"
            )

            fig.update_traces(
                textposition="outside",
                texttemplate="%{x:.2f}%",
                cliponaxis=False
            )

            fig.update_yaxes(
                categoryorder="array",
                categoryarray=filtered.sort_values(
                    "negative_review_pct"
                )["brand"].tolist(),
                title_text=""
            )
            fig.update_xaxes(
                ticksuffix="%",
                range=[
                    0,
                    filtered["negative_review_pct"].max()
                    * 1.3
                ]
            )

            show_chart(fig, 560)

        st.divider()

        st.subheader("Brand comparison")

        st.caption(
            "Negative reviews are defined as ratings "
            "of one or two stars."
        )

        show_table(filtered)


# =====================================================
# RATING TRENDS
# =====================================================

elif page == "Rating Trends":

    page_header(
        "ANALYTICS / TRENDS",
        "Rating trends",
        "Explore how customer satisfaction has changed "
        "over time."
    )

    data = load_data("""
        SELECT
            b.name AS brand,
            DATE_TRUNC('quarter', r.reviewed_on)::date
                AS quarter,
            COUNT(*) AS total_reviews,
            ROUND(AVG(r.rating), 2) AS avg_rating
        FROM review r
        JOIN product p ON r.asin = p.asin
        JOIN brand b ON p.brand_id = b.brand_id
        WHERE NOT r.is_synthetic
        GROUP BY b.name, quarter
        ORDER BY quarter;
    """)

    data["avg_rating"] = pd.to_numeric(
        data["avg_rating"]
    )

    data["quarter"] = pd.to_datetime(data["quarter"])

    brands = sorted(data["brand"].unique())

    selected = st.multiselect(
        "Compare Brands",
        brands,
        default=brands[:3]
    )

    filtered = data[
        data["brand"].isin(selected)
    ].copy()

    if filtered.empty:

        st.info("Select at least one brand.")

    else:

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Selected Brands",
            len(selected)
        )

        col2.metric(
            "Total Reviews",
            f"{filtered['total_reviews'].sum():,}"
        )

        col3.metric(
            "Quarters Represented",
            filtered["quarter"].nunique()
        )

        fig = px.line(
            filtered.sort_values("quarter"),
            x="quarter",
            y="avg_rating",
            color="brand",
            markers=True,
            color_discrete_sequence=PALETTE,
            title="Quarterly Average Ratings",
            labels=LABELS
        )

        fig.update_yaxes(range=[1, 5])

        fig.update_traces(
            line=dict(width=2.5),
            marker=dict(size=7)
        )

        show_chart(fig, 460)

        st.subheader("Review volume over time")

        fig = px.line(
            filtered.sort_values("quarter"),
            x="quarter",
            y="total_reviews",
            color="brand",
            color_discrete_sequence=PALETTE,
            title="Quarterly Review Volume",
            labels=LABELS
        )

        show_chart(fig, 330)

        st.caption(
            "Review volume provides context for changes "
            "in quarterly average ratings."
        )

        st.divider()

        st.subheader("Quarterly breakdown")

        show_table(filtered)


# =====================================================
# SIZE ANALYSIS
# =====================================================

elif page == "Size Analysis":

    page_header(
        "ANALYTICS / SIZE",
        "Size analysis",
        "Identify patterns in customer satisfaction "
        "across standardized clothing sizes."
    )

    data = load_data("""
        SELECT
            b.name AS brand,
            s.standard_size,
            COUNT(*) AS total_reviews,
            ROUND(AVG(r.rating), 2) AS avg_rating,
            ROUND(
                100.0 * COUNT(*) FILTER (
                    WHERE r.rating <= 2
                ) / COUNT(*), 2
            ) AS negative_review_pct
        FROM review r
        JOIN product p ON r.asin = p.asin
        JOIN brand b ON p.brand_id = b.brand_id
        JOIN size s ON r.size_label = s.size_label
        WHERE NOT r.is_synthetic
            AND s.standard_size IS NOT NULL
        GROUP BY b.name, s.standard_size
        HAVING COUNT(*) >= 30
        ORDER BY negative_review_pct DESC;
    """)

    data["avg_rating"] = pd.to_numeric(
        data["avg_rating"]
    )

    data["negative_review_pct"] = pd.to_numeric(
        data["negative_review_pct"]
    )

    brand = st.selectbox(
        "Select Brand",
        sorted(data["brand"].unique())
    )

    filtered = data[data["brand"] == brand]

    if not filtered.empty:

        worst = filtered.loc[
            filtered["negative_review_pct"].idxmax()
        ]

        best = filtered.loc[
            filtered["avg_rating"].idxmax()
        ]

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Sizes Analyzed",
            len(filtered)
        )

        col2.metric(
            "Highest Rated Size",
            best["standard_size"]
        )

        col3.metric(
            "Highest Negative Rate",
            f"{worst['negative_review_pct']:.2f}%"
        )

        insight(
            f"Size <strong>{worst['standard_size']}</strong> "
            f"has the highest negative review percentage "
            f"for {brand}, based on "
            f"{worst['total_reviews']:,} reviews."
        )

        preferred_sizes = [
            "XXS", "XS", "S", "M", "L",
            "XL", "XXL", "3XL", "4XL",
            "5XL", "One Size"
        ]

        available_sizes = filtered["standard_size"].unique().tolist()

        ordered_sizes = [
            size for size in preferred_sizes
            if size in available_sizes
        ]

        ordered_sizes += [
            size for size in available_sizes
            if size not in ordered_sizes
        ]

        size_order = {
            "standard_size": ordered_sizes
        }

        col1, col2 = st.columns(2)

        with col1:

            fig = px.bar(
                filtered,
                x="standard_size",
                y="negative_review_pct",
                color="negative_review_pct",
                color_continuous_scale=[
                    "#DCE5D7",
                    "#A3B39D",
                    "#526B54"
                ],
                title="Negative Reviews by Size",
                category_orders=size_order,
                labels=LABELS,
                text_auto=".1f"
            )

            fig.update_layout(
                coloraxis_showscale=False
            )

            fig.update_yaxes(ticksuffix="%")

            show_chart(fig)

        with col2:

            fig = px.bar(
                filtered,
                x="standard_size",
                y="avg_rating",
                title="Average Rating by Size",
                category_orders=size_order,
                labels=LABELS,
                color_discrete_sequence=[OLIVE],
                text_auto=".2f"
            )

            fig.update_yaxes(range=[0, 5])

            show_chart(fig)

        st.divider()

        st.subheader("Size breakdown")

        show_table(filtered)

    st.caption(
        "Only sizes with at least 30 reviews are included. "
        "Negative ratings indicate potential issues, "
        "not necessarily confirmed sizing complaints."
    )


# =====================================================
# COLOR ANALYSIS
# =====================================================

elif page == "Color Analysis":

    page_header(
        "ANALYTICS / COLOR",
        "Color analysis",
        "Compare customer satisfaction across "
        "standardized color families."
    )

    data = load_data("""
        SELECT
            b.name AS brand,
            c.color_family,
            COUNT(*) AS total_reviews,
            ROUND(AVG(r.rating), 2) AS avg_rating,
            ROUND(
                100.0 * COUNT(*) FILTER (
                    WHERE r.rating <= 2
                ) / COUNT(*), 2
            ) AS negative_review_pct
        FROM review r
        JOIN product p ON r.asin = p.asin
        JOIN brand b ON p.brand_id = b.brand_id
        JOIN color c ON r.color_label = c.color_label
        WHERE NOT r.is_synthetic
        GROUP BY b.name, c.color_family
        HAVING COUNT(*) >= 30
        ORDER BY negative_review_pct DESC;
    """)

    data["avg_rating"] = pd.to_numeric(
        data["avg_rating"]
    )

    data["negative_review_pct"] = pd.to_numeric(
        data["negative_review_pct"]
    )

    brand = st.selectbox(
        "Select Brand",
        sorted(data["brand"].unique())
    )

    filtered = data[data["brand"] == brand]

    if not filtered.empty:

        worst = filtered.loc[
            filtered["negative_review_pct"].idxmax()
        ]

        best = filtered.loc[
            filtered["avg_rating"].idxmax()
        ]

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Colors Analyzed",
            len(filtered)
        )

        col2.metric(
            "Highest Rated Color",
            str(best["color_family"]).title()
        )

        col3.metric(
            "Highest Negative Rate",
            f"{worst['negative_review_pct']:.2f}%"
        )

        insight(
            f"The <strong>{worst['color_family']}</strong> "
            f"color family has the highest negative review "
            f"percentage for {brand}, based on "
            f"{worst['total_reviews']:,} reviews."
        )

        color_map = {
            "black": "#343A36",
            "white": "#D8D8D0",
            "gray": "#92958F",
            "grey": "#92958F",
            "blue": "#7896AD",
            "red": "#B96F68",
            "green": "#82977D",
            "pink": "#D2A2A5",
            "purple": "#A293B5",
            "yellow": "#D5BF78",
            "orange": "#CE9C72",
            "brown": "#927762",
            "beige": "#C9B89C",
            "multi": "#9CA9A2",
            "navy": "#475D78"
        }

        fig = px.bar(
            filtered.sort_values(
                "negative_review_pct"
            ),
            x="negative_review_pct",
            y="color_family",
            orientation="h",
            color="color_family",
            color_discrete_map=color_map,
            color_discrete_sequence=PALETTE,
            title="Negative Reviews by Color",
            labels=LABELS,
            text_auto=".1f"
        )

        fig.update_layout(showlegend=False)

        fig.update_yaxes(
            categoryorder="array",
            categoryarray=filtered.sort_values(
                "negative_review_pct"
            )["color_family"].tolist()
        )

        fig.update_xaxes(
            ticksuffix="%",
            range=[
                0,
                max(
                    1,
                    filtered["negative_review_pct"].max()
                    * 1.2
                )
            ]
        )

        fig.update_traces(textposition="outside")

        show_chart(
            fig,
            max(400, len(filtered) * 32 + 100)
        )

        st.divider()

        st.subheader("Color breakdown")

        show_table(filtered)

    st.caption(
        "Only colors with at least 30 reviews are included. "
        "Negative ratings do not necessarily indicate "
        "a color-specific complaint."
    )


# =====================================================
# DATABASE PERFORMANCE
# =====================================================

elif page == "Database Performance":

    page_header(
        "ENGINEERING / PERFORMANCE",
        "Behind the data",
        "Evaluate the physical database design supporting "
        "Tailor's analytical workload."
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Best Index Speedup",
        "107.91x"
    )

    col2.metric(
        "Execution Time Reduction",
        "99.07%"
    )

    col3.metric(
        "Runs per Configuration",
        "5"
    )

    insight(
        "The <strong>partial covering index</strong> "
        "achieved the fastest median execution time, "
        "reducing product-level review retrieval from "
        "<strong>14.460 ms</strong> to "
        "<strong>0.134 ms</strong>."
    )

    st.divider()

    st.subheader("01 / Indexing experiments")

    st.caption(
        "Median query execution time across five "
        "experimental runs per configuration."
    )

    performance = pd.DataFrame({
        "Configuration": [
            "Baseline",
            "ASIN-first composite",
            "Date-first composite",
            "Partial covering index"
        ],
        "Median Execution Time (ms)": [
            14.460, 0.185, 2.096, 0.134
        ],
        "Speedup": [
            1.00, 78.16, 6.90, 107.91
        ],
        "Reduction (%)": [
            0.00, 98.72, 85.50, 99.07
        ],
        "Index Size": [
            "No additional index",
            "8128 kB",
            "8128 kB",
            "14 MB"
        ]
    })

    log_scale = st.toggle(
        "Use logarithmic scale",
        value=False
    )

    fig = px.bar(
        performance,
        x="Configuration",
        y="Median Execution Time (ms)",
        color="Configuration",
        color_discrete_map=PERFORMANCE_COLORS,
        title="Query Execution Time",
        text_auto=".3f",
        log_y=log_scale
    )

    fig.update_layout(showlegend=False)
    fig.update_traces(textposition="outside")

    show_chart(fig, 420)

    st.dataframe(
        performance,
        hide_index=True,
        width="stretch"
    )

    st.markdown(
        "**Why column order matters:** "
        "The ASIN-first composite index performs better "
        "for this query because it filters by product "
        "using equality before applying a date range."
    )

    st.markdown(
        "**Why the covering index performs best:** "
        "The index contains the attributes required by "
        "the query, enabling an index-only scan with "
        "zero heap fetches in the recorded experiment."
    )

    st.divider()

    st.subheader("02 / Insertion overhead")

    st.caption(
        "Faster retrieval comes with additional "
        "index maintenance costs during insertion."
    )

    inserts = pd.DataFrame({
        "Configuration": [
            "Baseline",
            "ASIN-first composite",
            "Date-first composite",
            "Partial covering index"
        ],
        "Execution Time (ms)": [
            24.813, 44.856, 51.628, 45.876
        ]
    })

    baseline_insert = inserts.iloc[0][
        "Execution Time (ms)"
    ]

    inserts["Overhead (%)"] = (
        (
            inserts["Execution Time (ms)"]
            / baseline_insert
        ) - 1
    ) * 100

    fig = px.bar(
        inserts,
        x="Configuration",
        y="Execution Time (ms)",
        color="Configuration",
        color_discrete_map=PERFORMANCE_COLORS,
        title="Insertion Cost by Index Configuration",
        text_auto=".3f"
    )

    fig.update_layout(showlegend=False)
    fig.update_traces(textposition="outside")

    show_chart(fig)

    st.dataframe(
        inserts.round(2),
        hide_index=True,
        width="stretch"
    )

    st.write(
        "Although the covering index provides the fastest "
        "retrieval performance, it increases insertion "
        "time and requires additional storage. This is "
        "a reasonable tradeoff for a read-heavy "
        "analytical application."
    )

    st.divider()

    st.subheader("03 / Materialized view")

    st.caption(
        "Precomputed brand-level statistics eliminate "
        "repeated aggregation for the overview dashboard."
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Standard Query",
        "48.931 ms"
    )

    col2.metric(
        "Materialized View",
        "0.010 ms"
    )

    col3.metric(
        "Storage",
        "16 kB"
    )

    col4.metric(
        "Refresh Time",
        "38.941 ms"
    )

    view_data = pd.DataFrame({
        "Configuration": [
            "Standard Query",
            "Materialized View"
        ],
        "Execution Time (ms)": [
            48.931,
            0.010
        ]
    })

    fig = px.bar(
        view_data,
        x="Configuration",
        y="Execution Time (ms)",
        color="Configuration",
        color_discrete_sequence=[CLAY, OLIVE],
        title="Aggregation Performance",
        text_auto=".3f"
    )

    fig.update_layout(showlegend=False)
    fig.update_traces(textposition="outside")

    show_chart(fig, 350)

    insight(
        "The materialized view stores precomputed "
        "statistics for all 17 brands. This avoids "
        "repeated joins and aggregations when loading "
        "the overview dashboard."
    )

    st.write(
        "The materialized view must be refreshed when "
        "the underlying data changes. This introduces "
        "a tradeoff between query performance and "
        "data freshness."
    )

    st.caption(
        "Performance values are recorded experimental "
        "results from the local PostgreSQL database, "
        "not live benchmarks. Index retrieval values "
        "represent five-run medians; insertion and "
        "materialized view values are individual "
        "recorded measurements."
    )



# =====================================================
# REVIEW INTELLIGENCE
# =====================================================

elif page == "Review Intelligence":

    render_review_intelligence(
        load_data=load_data,
        page_header=page_header,
        insight=insight,
        show_chart=show_chart,
        show_table=show_table
    )
