"""Ecommerce insights app: reads pipeline artifacts; the review box calls the scoring API."""

from __future__ import annotations

import json
import os
from pathlib import Path

import httpx
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ART = Path(os.environ.get("SHOPML_ARTIFACTS", Path(__file__).resolve().parents[1] / "artifacts"))
API = os.environ.get("SHOPML_API_URL", "http://localhost:8000")

st.set_page_config(page_title="Ecommerce insights", layout="wide")


@st.cache_data
def load_json(rel: str) -> dict:
    return json.loads((ART / rel).read_text())


@st.cache_data
def load(rel: str) -> pd.DataFrame:
    return pd.read_parquet(ART / rel)


st.title("Ecommerce insights")
st.caption(
    "Showcase project on public data: Olist (Brazil, 2016-2018), UCI Online Retail II (UK, 2009-2011), ASOS experiments."
)

tab_over, tab_ab, tab_fc, tab_churn, tab_rev = st.tabs(["Overview", "A/B tests", "Forecast", "Churn", "Reviews"])

with tab_over:
    s = load_json("stats/summary.json")
    o, lv = s["overview"], s["late_vs_on_time"]
    c = st.columns(5)
    c[0].metric("Delivered orders", f"{o['orders']:,}")
    c[1].metric("Revenue", f"R$ {o['revenue_brl'] / 1e6:.1f} M")
    c[2].metric("Late deliveries", f"{o['late_share']:.1%}")
    c[3].metric("Mean review", f"{o['mean_review']:.2f} / 5")
    c[4].metric("Repeat customers", f"{o['repeat_customer_share']:.1%}")
    m = load("stats/monthly.parquet")
    st.plotly_chart(px.bar(m, x="month", y="orders", title="Orders per month"), width="stretch")
    st.subheader("Late delivery and review score")
    st.write(
        f"Late orders average **{lv['mean_score_late']:.2f}** stars vs **{lv['mean_score_on_time']:.2f}** on time: "
        f"a drop of {lv['score_drop']:.2f} (95% CI {lv['score_drop_ci_low']:.2f} to {lv['score_drop_ci_high']:.2f}). "
        f"1-2 star share: {lv['bad_review_share_late']:.0%} late vs {lv['bad_review_share_on_time']:.0%} on time. "
        f"Mann-Whitney p < 1e-300, rank-biserial {lv['rank_biserial']:.2f}, Cramer's V {lv['cramers_v']:.2f}."
    )
    b = load("stats/delay_buckets.parquet")
    st.plotly_chart(
        px.bar(b, x="delivery", y="mean_score", text_auto=".2f", title="Mean review score by delivery timing"),
        width="stretch",
    )

with tab_ab:
    s = load_json("abtest/summary.json")
    c = st.columns(4)
    c[0].metric("Experiments", s["experiments"])
    c[1].metric("Tests (variant x metric)", s["tests"])
    c[2].metric("Significant, raw p<0.05", s["significant_raw"])
    c[3].metric("After Benjamini-Hochberg", s["significant_bh"])
    st.write(
        f"**Peeking:** {s['peeking_ever_significant']} tests crossed p<0.05 on some daily look; {s['peeking_false_early_wins']} of them "
        "were not significant at the end. Stopping at the first good look ships those as wins."
    )
    r = load("abtest/results.parquet")
    metric = st.selectbox("Metric", sorted(r["metric_id"].unique()), format_func=lambda x: f"metric {x}")
    view = r[r["metric_id"] == metric].sort_values("p")
    fig = go.Figure(
        go.Scatter(
            x=view["lift_pct"],
            y=view["experiment_id"] + " v" + view["variant_id"].astype(str),
            mode="markers",
            error_x={
                "type": "data",
                "symmetric": False,
                "array": view["ci_high_pct"] - view["lift_pct"],
                "arrayminus": view["lift_pct"] - view["ci_low_pct"],
            },
            marker={"color": view["significant_bh"].map({True: "#1971c2", False: "#adb5bd"})},
        )
    )
    fig.add_vline(x=0, line_dash="dot")
    fig.update_layout(
        title="Lift with 95% CI (blue: significant after BH)", height=max(400, 14 * len(view)), xaxis_title="lift %"
    )
    st.plotly_chart(fig, width="stretch")
    curve = load("abtest/example_curve.parquet")
    curve = curve[curve["metric_id"] == curve["metric_id"].min()]
    st.plotly_chart(
        px.line(
            curve,
            x="time_since_start",
            y="p",
            color="variant_id",
            log_y=True,
            title=f"p-value over time, experiment {curve['experiment_id'].iat[0]}",
        ),
        width="stretch",
    )
    st.dataframe(
        view[
            [
                "experiment_id",
                "variant_id",
                "days",
                "n_control",
                "n_treatment",
                "lift_pct",
                "ci_low_pct",
                "ci_high_pct",
                "p",
                "mde_pct",
                "significant_bh",
            ]
        ],
        hide_index=True,
        width="stretch",
    )

with tab_fc:
    s = load_json("forecast/summary.json")
    bm = pd.DataFrame(s["by_model"]).T.reset_index(names="model").sort_values("wape")
    c = st.columns(3)
    c[0].metric("Best model", s["best_model"])
    c[1].metric("Backtest WAPE", f"{bm['wape'].iat[0]:.1%}")
    c[2].metric("80% interval", f"+/- {s['interval80_halfwidth']:.0f} orders/day")
    series, fc = load("forecast/series.parquet"), load("forecast/forecast.parquet")
    fig = go.Figure()
    fig.add_scatter(x=series["ds"], y=series["orders"], name="orders", line={"color": "#495057"})
    fig.add_scatter(x=fc["ds"], y=fc["yhat_upper"], line={"width": 0}, showlegend=False)
    fig.add_scatter(
        x=fc["ds"],
        y=fc["yhat_lower"],
        fill="tonexty",
        line={"width": 0},
        name="80% interval",
        fillcolor="rgba(25,113,194,0.2)",
    )
    fig.add_scatter(x=fc["ds"], y=fc["yhat"], name="forecast", line={"color": "#1971c2"})
    fig.update_layout(title="Daily orders and next 28 days")
    st.plotly_chart(fig, width="stretch")
    st.write(
        f"Rolling-origin backtest, {s['folds']} folds of {s['horizon_days']} days. Prophet 80% interval coverage: {s['prophet_coverage80']:.0%}."
    )
    st.dataframe(bm, hide_index=True, width="stretch")
    st.plotly_chart(
        px.line(
            load("forecast/backtest.parquet"), x="origin", y="wape", color="model", markers=True, title="WAPE per fold"
        ),
        width="stretch",
    )

with tab_churn:
    s = load_json("churn/summary.json")
    best = s["models"][s["best_model"]]
    c = st.columns(4)
    c[0].metric("ROC AUC", f"{best['roc_auc']:.3f}")
    c[1].metric("PR AUC", f"{best['pr_auc']:.3f}")
    c[2].metric("Top-decile lift", f"{best['top_decile_lift']:.2f}x")
    c[3].metric("Churn rate (test)", f"{best['base_rate']:.1%}")
    st.caption(
        f"Snapshot {s['test_cutoff']}: churn = no purchase in the next {s['label_days']} days. Trained on {s['train_rows']:,} earlier snapshots."
    )
    left, right = st.columns(2)
    g = load("churn/shap_global.parquet")
    left.plotly_chart(
        px.bar(
            g.sort_values("mean_abs_shap"),
            x="mean_abs_shap",
            y="feature",
            orientation="h",
            title="Feature impact (mean |SHAP|)",
        ),
        width="stretch",
    )
    cal = load("churn/calibration.parquet")
    fig = px.scatter(cal, x="predicted", y="observed", title="Calibration (deciles)")
    fig.add_shape(type="line", x0=0, y0=0, x1=1, y1=1, line={"dash": "dot"})
    right.plotly_chart(fig, width="stretch")
    st.subheader("Retention campaign")
    st.caption("Assumes R$120 value per saved customer, R$5 per contact, 20% of contacted churners saved.")
    st.dataframe(load("churn/campaign.parquet"), hide_index=True, width="stretch")
    st.subheader("Why this customer")
    sv, sf = load("churn/shap_values.parquet"), load("churn/shap_features.parquet")
    cust = st.selectbox("Customer", sv["customer_id"].head(200))
    row_v, row_f = sv[sv["customer_id"] == cust].iloc[0], sf[sf["customer_id"] == cust].iloc[0]
    feats = [f for f in g["feature"] if not f.startswith("month_")]
    local = pd.DataFrame(
        {"feature": feats, "impact": [row_v[f] for f in feats], "value": [row_f[f] for f in feats]}
    ).sort_values("impact")
    st.plotly_chart(
        px.bar(
            local,
            x="impact",
            y="feature",
            orientation="h",
            hover_data=["value"],
            color=local["impact"].gt(0).map({True: "raises churn risk", False: "lowers churn risk"}),
            color_discrete_map={"raises churn risk": "#c92a2a", "lowers churn risk": "#2b8a3e"},
            labels={"color": ""},
            title="Why this score (SHAP)",
        ),
        width="stretch",
    )

with tab_rev:
    s = load_json("nlp/summary.json")
    st.write(
        f"{s['train_reviews']:,} training and {s['test_reviews']:,} test reviews (Portuguese), split by date at {s['split_at']}. "
        "Labels from stars: 1-2 negative, 3 neutral, 4-5 positive."
    )
    st.dataframe(load("nlp/metrics.parquet"), hide_index=True, width="stretch")
    st.subheader("What negative reviews are about")
    tp = load("topics/topics.parquet")
    st.plotly_chart(
        px.bar(
            tp.groupby("label", as_index=False)["reviews"].sum().sort_values("reviews"),
            x="reviews",
            y="label",
            orientation="h",
            title="Complaint themes in negative reviews",
        ),
        width="stretch",
    )
    st.dataframe(tp[["label", "reviews", "share", "keywords", "example"]], hide_index=True, width="stretch")
    st.subheader("Try a review")
    text = st.text_area("Review text (Portuguese works best)", "O produto chegou atrasado e veio quebrado.")
    if st.button("Score"):
        try:
            r = httpx.post(f"{API}/v1/sentiment", json={"texts": [text]}, timeout=10)
            r.raise_for_status()
            res = r.json()["results"][0]
            probs = res["probabilities"]
            st.success(f"**{res['label'].capitalize()}** ({probs[res['label']]:.0%})")
            cols = st.columns(len(probs))
            for col, (label, p) in zip(cols, sorted(probs.items(), key=lambda kv: -kv[1]), strict=True):
                col.metric(label.capitalize(), f"{p:.0%}")
        except httpx.HTTPError as e:
            st.error(f"Scoring API not reachable at {API}: {e}")
