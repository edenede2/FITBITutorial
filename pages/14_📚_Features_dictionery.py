from pathlib import Path

import polars as pl
import streamlit as st

st.set_page_config(page_title="Feature dictionary", page_icon="📚", layout="wide")
st.title("Feature dictionary")
st.write("Search for a column to see its meaning, calculation and source file.")

dictionary = Path(__file__).parent / "assets" / "features_dict.csv"
features = pl.read_csv(dictionary, encoding="utf8")
query = st.text_input("Search", placeholder="Feature, file or description").strip().lower()
field = st.radio("Search in", ["Feature and file", "Feature", "File", "Description"], horizontal=True)
fields = ["Feature", "File"] if field == "Feature and file" else [field]
if query:
    features = features.filter(pl.any_horizontal([
        pl.col(name).fill_null("").str.to_lowercase().str.contains(query, literal=True) for name in fields
    ]))
file_name = st.selectbox("Source file", [None, *sorted(features["File"].unique())],
                         format_func=lambda value: value or "All files")
if file_name:
    features = features.filter(pl.col("File") == file_name)
st.caption(f"{len(features)} definitions")
st.dataframe(features.select("Feature", "File", "Type", "Description",
                            pl.col("Proccess").str.replace_all("/n", "\n", literal=True).alias("Calculation"),
                            "Page"), hide_index=True, use_container_width=True)
