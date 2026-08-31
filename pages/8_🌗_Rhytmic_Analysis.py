from pathlib import Path

import polars as pl
import streamlit as st


PAGE_DIR = Path(__file__).resolve().parent
ASSET_DIR = PAGE_DIR / "assets" / "rhythmic"
FEATURES_PATH = PAGE_DIR / "assets" / "features_dict.csv"
PREVIEW_ROWS = 100


OUTPUTS = [
    {
        "Output": "Participant fit results",
        "Scope": "One row per retained window",
        "Production file": "{subject} cosinor.csv",
        "Example": "participant_001_cosinor.csv",
        "Purpose": "Settings, missingness audit, fit statistics, rhythm parameters, confidence intervals, and parameter p values.",
    },
    {
        "Output": "Participant preprocessed data",
        "Scope": "Downsampled observations per retained window",
        "Production file": "{subject} cosinor preprocessed data ({signal}).parquet",
        "Example": "participant_001_cosinor_preprocessed_data_BpmMean.parquet",
        "Purpose": "Observed and optionally interpolated values supplied to the model, with pre-downsampling missingness counts.",
    },
    {
        "Output": "All-participant fit results",
        "Scope": "One row per participant and retained window",
        "Production file": "all_subjects_cosinor_w{window}_incr{increment}_ds{downsample}_mThr{threshold}_inp_{interpolation}.csv",
        "Example": "all_subjects_cosinor.csv",
        "Purpose": "Participant fit-result tables concatenated for analysis.",
    },
    {
        "Output": "All-participant summary",
        "Scope": "One row per participant",
        "Production file": "all_subjects_cosinor_agg_w{window}_incr{increment}_ds{downsample}_mThr{threshold}_inp_{interpolation}.csv",
        "Example": "all_subjects_cosinor_agg.csv",
        "Purpose": "Ordinary numeric summaries of fit and rhythm parameters across retained windows.",
    },
    {
        "Output": "All-participant preprocessed data",
        "Scope": "Downsampled observations per retained window",
        "Production file": "all_subjects_cosinor_preprocessed_data_w{window}_incr{increment}_ds{downsample}_mThr{threshold}_inp_{interpolation}.parquet",
        "Example": "all_subjects_cosinor_preprocessed_data.parquet",
        "Purpose": "Concatenated inputs used by the window-level fits.",
    },
    {
        "Output": "Visualization observations",
        "Scope": "Observed points per retained window",
        "Production file": "all_subjects_visu_w{window}_incr{increment}_ds{downsample}_mThr{threshold}_inp_{interpolation}.parquet",
        "Example": "all_subjects_visu.parquet",
        "Purpose": "Observed and interpolated series on the visualization x scale.",
    },
    {
        "Output": "Visualization estimates",
        "Scope": "Fitted curve points per retained window",
        "Production file": "all_subjects_estimates_w{window}_incr{increment}_ds{downsample}_mThr{threshold}_inp_{interpolation}.parquet",
        "Example": "all_subjects_estimates.parquet",
        "Purpose": "Dense x/y points returned by CosinorPy for plotting the fitted curve.",
    },
]


@st.cache_data(show_spinner=False)
def read_table(path_string: str) -> pl.DataFrame:
    path = Path(path_string)
    if path.suffix.casefold() == ".parquet":
        return pl.read_parquet(path)
    return pl.read_csv(path)


st.set_page_config(
    page_title="Rhythmic Analysis",
    page_icon="🌗",
    layout="wide",
)

st.title("Rhythmic Analysis Step")
st.caption("Fit a one-component cosinor model to retained windows of a minute-resolution Fitbit signal.")

st.header("Before you begin")
st.markdown(
    """
Complete the **Combine Step** first. Rhythmic analysis reads the selected participants' minute-resolution
`Heart Rate and Steps and Sleep Aggregated` data and requires a valid `DateAndMinute` column plus the
selected signal:

- `BpmMean` for heart rate (the default),
- `StepsInMinute` for steps, or
- `Temperature` for temperature.

Temperature analysis works only when the selected minute-resolution input actually contains a
`Temperature` column. It is offered by the interface but is not created by the standard combined-file
schema.
"""
)

st.header("FitbitDash workflow")
st.markdown(
    """
1. Select the project and participants, then choose whether travel dates (`not_in_israel`) and daylight-saving-change dates (`is_dst_change`) may be included. Both are excluded by default.
2. Define fixed windows from the first available midnight through the end of the record. A window shorter than its requested number of minutes is skipped.
3. Reject a window when its overall signal missingness exceeds the selected threshold.
4. Within each calendar date, calculate consecutive null runs before downsampling. Reject the window when the longest run exceeds the configured limit.
5. Downsample into time bins. A bin mean is retained only when the bin has at least as many non-missing as missing observations.
6. If interpolation is selected, initialize gaps with linear/fill operations, apply additive seasonal decomposition, interpolate the seasonally adjusted series, and add the seasonal component back.
7. Fit each retained window with `CosinorPy.cosinor.fit_me`, using one component, confidence intervals, and a period equal to `window size × 60 ÷ downsample rate` observations.
8. Write per-window results and preprocessing/visualization tables, then calculate participant summaries across the retained windows.
"""
)

st.header("Current controls and defaults")
controls = pl.DataFrame(
    {
        "Control": [
            "Include travel dates",
            "Include DST-change dates",
            "Window size",
            "Increment size",
            "Downsample rate",
            "Window missing-data threshold",
            "Maximum missing sequence per day",
            "Data interpolation",
            "Signal",
        ],
        "Range / choices": [
            "On / off",
            "On / off",
            "12–168 hours, step 12",
            "0–100, step 10",
            "1–120 minutes",
            "0–100%",
            "0–100 in the UI",
            "On / off",
            "BpmMean, StepsInMinute, Temperature",
        ],
        "Default": ["Off", "Off", "24 hours", "50", "5 minutes", "10%", "10", "Off", "BpmMean"],
    }
)
st.dataframe(controls, use_container_width=True, hide_index=True)

st.warning(
    "The Increment size control is labeled as a percentage, but the current runtime passes its value "
    "as hours and stores `incrementSize (minutes)` as that value multiplied by 60. For example, the "
    "default value 50 behaves as a 50-hour increment—not as 50% of a 24-hour window. Record and verify "
    "the effective increment before interpreting overlapping-window results."
)
st.warning(
    "The Maximum missing sequence control is also percentage-like in the interface. The runtime "
    "converts it to minutes as `value / 100 × 1,440`; the default 10 therefore permits a maximum run "
    "of 144 missing minutes within a calendar date. This limit is not scaled to the selected window size."
)

st.header("The one-component cosinor fit")
st.markdown(
    """
The fitted model represents the signal as a rhythm-adjusted mean (the **mesor**) plus one cosine
oscillation. **Amplitude** is the fitted distance from the mesor to the peak, and **acrophase** locates
that peak within the modeled cycle. FitbitDash stores acrophase in radians and also converts it into
minutes, clock time, and a window-relative datetime.

Use `AIC` and `BIC` for relative model comparisons on comparable data, `r_squared` and
`r_squared_adj` for explained variation, and the confidence intervals and p values to evaluate parameter
uncertainty. The model F statistic and its p value test the fitted regression as a whole. See the official
[CosinorPy `fit_me` documentation](https://github.com/mmoskon/CosinorPy/blob/master/docs/docs_cosinor.md)
for the returned model, statistics, rhythm parameters, and estimated curve.
"""
)

st.info(
    "In the aggregate output, `nDays` is the number of retained fitting windows. With overlapping, "
    "sub-day, or multi-day windows, it is not necessarily a number of unique calendar days."
)
st.info(
    "Aggregate acrophase columns use ordinary arithmetic mean, standard deviation, median, minimum, "
    "and maximum. They are not circular means or other circular statistics, so treat summaries near "
    "the midnight wraparound with particular care."
)

st.header("Output catalog")
catalog = pl.DataFrame(OUTPUTS).select("Output", "Scope", "Production file", "Purpose")
st.dataframe(catalog, use_container_width=True, hide_index=True, height=430)
st.caption(
    "The placeholders in production filenames record the window, increment, downsampling, missingness, "
    "and interpolation settings. FitbitDash also writes JSON visualization data and per-window pickle "
    "model objects; those serialized artifacts are not tabular preview outputs and are intentionally not shown here."
)

st.header("De-identified output examples")
st.markdown(
    "The participant identifiers and dates below are synthetic. Measurements and null patterns are retained; "
    f"each preview is limited to the first {PREVIEW_ROWS} rows. See the asset README for the transformation summary."
)

for output in OUTPUTS:
    path = ASSET_DIR / output["Example"]
    with st.expander(f"{output['Output']} — {output['Example']}"):
        try:
            frame = read_table(str(path))
        except (OSError, pl.exceptions.PolarsError) as error:
            st.error(f"Could not load this tutorial asset: {error}")
            continue
        st.caption(f"{frame.height:,} rows × {frame.width:,} columns; showing up to {PREVIEW_ROWS} rows.")
        st.dataframe(
            frame.head(PREVIEW_ROWS),
            use_container_width=True,
            hide_index=True,
            height=420,
        )

st.header("Rhythmic feature reference")
st.markdown(
    "This table is filtered from the tutorial's main feature dictionary. Repeated features are expected when "
    "the same field appears in more than one production output family."
)
features = pl.read_csv(FEATURES_PATH, encoding="ISO-8859-1")
rhythmic_features = (
    features.filter(pl.col("Page").str.to_lowercase() == "rhythmic analysis")
    .select("Feature", "Type", "Description", "Proccess", "File")
    .sort("File", "Feature")
)
st.dataframe(rhythmic_features, use_container_width=True, hide_index=True, height=600)
