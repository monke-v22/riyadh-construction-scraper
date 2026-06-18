import streamlit as st
import pandas as pd
from pathlib import Path

st.set_page_config(
    page_title="Riyadh Construction Companies Dashboard",
    page_icon="🏗️",
    layout="wide",
)

CSV_FILE = "data/riyadh_construction_companies.csv"


@st.cache_data
def load_data():
    path = Path(CSV_FILE)
    if not path.exists():
        st.error(f"{CSV_FILE} not found. Run the scraper first.")
        return pd.DataFrame()
    df = pd.read_csv(path, encoding="utf-8-sig")
    df = df.drop(columns=[c for c in ["latitude", "longitude", "place_id"] if c in df.columns], errors="ignore")
    return df


df = load_data()

st.title("🏗️ Riyadh Construction Companies")
st.markdown("Scraped from Google Maps")

if df.empty:
    st.stop()

col1, col2, col3, col4, col5 = st.columns(5)
col1.metric("Total Companies", len(df))
col2.metric("With Phone", f"{df['phone'].notna().sum()} ({df['phone'].notna().sum()/len(df)*100:.0f}%)")
col3.metric("With Website", f"{df['website'].notna().sum()} ({df['website'].notna().sum()/len(df)*100:.0f}%)")
col4.metric("With Rating", f"{df['rating'].notna().sum()} ({df['rating'].notna().sum()/len(df)*100:.0f}%)")
col5.metric("Avg Rating", f"{df['rating'].mean():.2f}" if df['rating'].notna().any() else "N/A")

st.divider()

st.subheader("Filter Data")
with st.expander("Filters", expanded=True):
    fcol1, fcol2, fcol3, fcol4 = st.columns(4)
    search = fcol1.text_input("Search company name", placeholder="e.g. Almarai")

    min_rating = fcol2.slider("Minimum rating", 0.0, 5.0, 0.0, 0.5)
    min_reviews = fcol3.number_input("Minimum reviews", 0, 5000, 0, step=50)

    phone_filter = fcol4.selectbox("Phone", ["All", "Has phone", "No phone"])
    website_filter = fcol4.selectbox("Website", ["All", "Has website", "No website"])

filtered = df.copy()
if search:
    filtered = filtered[filtered["company_name"].str.contains(search, case=False, na=False)]
filtered = filtered[filtered["rating"].fillna(0) >= min_rating] if "rating" in filtered.columns else filtered
filtered = filtered[filtered["reviews"].fillna(0) >= min_reviews] if "reviews" in filtered.columns else filtered
if phone_filter == "Has phone":
    filtered = filtered[filtered["phone"].notna()]
elif phone_filter == "No phone":
    filtered = filtered[filtered["phone"].isna()]
if website_filter == "Has website":
    filtered = filtered[filtered["website"].notna()]
elif website_filter == "No website":
    filtered = filtered[filtered["website"].isna()]

st.subheader(f"Companies ({len(filtered)} rows)")
st.dataframe(filtered, use_container_width=True, hide_index=True)

if not filtered.empty:
    st.download_button(
        "📥 Download filtered data as CSV",
        filtered.to_csv(index=False, encoding="utf-8-sig").encode("utf-8-sig"),
        "filtered_companies.csv",
        "text/csv",
    )

st.divider()

col_a, col_b = st.columns(2)
if "rating" in filtered.columns and filtered["rating"].notna().any():
    with col_a:
        st.subheader("Rating Distribution")
        bins = [0, 1, 2, 3, 4, 5]
        labels = ["0-1", "1-2", "2-3", "3-4", "4-5"]
        rating_bins = pd.cut(filtered["rating"].dropna(), bins=bins, labels=labels, right=True)
        rating_counts = rating_bins.value_counts().sort_index()
        st.bar_chart(rating_counts)

if "reviews" in filtered.columns and filtered["reviews"].notna().any():
    with col_b:
        st.subheader("Top 10 Most Reviewed")
        top_reviewed = filtered.nlargest(10, "reviews")[["company_name", "reviews"]].set_index("company_name")
        st.bar_chart(top_reviewed)
