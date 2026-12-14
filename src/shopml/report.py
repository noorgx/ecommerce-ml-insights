"""artifacts/report.html: one self-contained page with the main results."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
import plotly.express as px
from jinja2 import Template

from shopml.config import ARTIFACTS

TEMPLATE = Template("""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Ecommerce insights report</title>
<style>body{font:15px/1.5 system-ui,sans-serif;max-width:1000px;margin:2rem auto;padding:0 1rem;color:#212529}
h1{font-size:1.6rem}h2{margin-top:2.2rem;border-bottom:1px solid #dee2e6;padding-bottom:.3rem}
table{border-collapse:collapse;margin:.6rem 0}td,th{border:1px solid #dee2e6;padding:.3rem .6rem;text-align:right}
th{background:#f1f3f5}td:first-child,th:first-child{text-align:left}.kpi{display:flex;gap:1rem;flex-wrap:wrap}
.kpi div{border:1px solid #dee2e6;border-radius:6px;padding:.6rem 1rem}.kpi b{display:block;font-size:1.3rem}small{color:#495057}</style>
{{ plotly_js }}</head><body>
<h1>Ecommerce insights report</h1><small>Showcase project on public data. Generated {{ generated }}.</small>

<h2>1. Delivery and reviews (Olist)</h2>
<div class="kpi"><div><b>{{ "{:,}".format(o.orders) }}</b>delivered orders</div><div><b>{{ "%.1f%%"|format(100*o.late_share) }}</b>late</div>
<div><b>{{ "%.2f"|format(lv.mean_score_late) }} vs {{ "%.2f"|format(lv.mean_score_on_time) }}</b>stars late vs on time</div>
<div><b>{{ "%.0f%%"|format(100*lv.bad_review_share_late) }}</b>1-2 star reviews when late</div></div>
<p>Score drop {{ "%.2f"|format(lv.score_drop) }} stars (95% bootstrap CI {{ "%.2f"|format(lv.score_drop_ci_low) }} to {{ "%.2f"|format(lv.score_drop_ci_high) }}),
Spearman rho {{ "%.2f"|format(lv.spearman_rho) }}, Cramer's V {{ "%.2f"|format(lv.cramers_v) }}.</p>{{ delay_chart }}

<h2>2. A/B tests (ASOS, {{ ab.experiments }} experiments)</h2>
<p>{{ ab.tests }} tests: {{ ab.significant_raw }} significant at p&lt;0.05, {{ ab.significant_bh }} after Benjamini-Hochberg.
Median minimum detectable effect {{ "%.2f"|format(ab.median_mde_pct) }}%. Peeking: {{ ab.peeking_false_early_wins }} tests looked significant on a daily check but were not at the end.</p>
{{ ab_table }}

<h2>3. Sales forecast (Olist daily orders)</h2>
<p>{{ fc.folds }}-fold rolling-origin backtest, {{ fc.horizon_days }}-day horizon. Best: <b>{{ fc.best_model }}</b>; 80% interval +/- {{ "%.0f"|format(fc.interval80_halfwidth) }} orders/day.</p>
{{ fc_table }}{{ fc_chart }}

<h2>4. Churn (UCI Online Retail II)</h2>
<p>Snapshot {{ ch.test_cutoff }}, churn = no purchase in {{ ch.label_days }} days. Best: <b>{{ ch.best_model }}</b>.</p>{{ ch_table }}{{ shap_chart }}{{ campaign }}

<h2>5. Review sentiment and topics (Olist, Portuguese)</h2>
<p>{{ "{:,}".format(nl.train_reviews) }} train / {{ "{:,}".format(nl.test_reviews) }} test reviews, split at {{ nl.split_at }}.</p>{{ nlp_table }}
<p>Complaint themes in {{ "{:,}".format(tp.negative_reviews) }} negative test reviews (k-means on multilingual MiniLM embeddings, labels from keyword rules):</p>{{ topics }}
</body></html>""")


def _table(df: pd.DataFrame, digits: int = 3) -> str:
    return df.round(digits).to_html(index=False, border=0)


def _chart(fig) -> str:  # type: ignore[no-untyped-def]
    fig.update_layout(height=360, margin={"l": 40, "r": 20, "t": 50, "b": 40})
    return str(fig.to_html(full_html=False, include_plotlyjs=False))


def render(root: Path = ARTIFACTS) -> Path:
    j = lambda rel: json.loads((root / rel).read_text())  # noqa: E731
    p = lambda rel: pd.read_parquet(root / rel)  # noqa: E731
    st, ab, fc, ch, nl = (
        j("stats/summary.json"),
        j("abtest/summary.json"),
        j("forecast/summary.json"),
        j("churn/summary.json"),
        j("nlp/summary.json"),
    )
    res = p("abtest/results.parquet")
    by_metric = (
        res.groupby("metric_id")
        .agg(
            tests=("p", "size"),
            significant_raw=("significant_raw", "sum"),
            significant_bh=("significant_bh", "sum"),
            median_mde_pct=("mde_pct", lambda s: s.abs().median()),
        )
        .reset_index()
    )
    series, fcast = p("forecast/series.parquet"), p("forecast/forecast.parquet")
    fig_fc = px.line(
        pd.concat(
            [
                series.assign(kind="actual").rename(columns={"orders": "y"})[["ds", "y", "kind"]],
                fcast.assign(kind="forecast").rename(columns={"yhat": "y"})[["ds", "y", "kind"]],
            ]
        ),
        x="ds",
        y="y",
        color="kind",
        title="Daily orders and forecast",
    )
    html = TEMPLATE.render(
        generated=datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"),
        plotly_js='<script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>',
        o=st["overview"],
        lv=st["late_vs_on_time"],
        ab=ab,
        fc=fc,
        ch=ch,
        nl=nl,
        tp=json.loads((root / "topics/summary.json").read_text()),
        delay_chart=_chart(
            px.bar(
                p("stats/delay_buckets.parquet"),
                x="delivery",
                y="mean_score",
                text_auto=".2f",
                title="Mean review score by delivery timing",
            )
        ),
        ab_table=_table(by_metric, 2),
        fc_table=_table(pd.DataFrame(fc["by_model"]).T.reset_index(names="model").sort_values("wape")),
        fc_chart=_chart(fig_fc),
        ch_table=_table(pd.DataFrame(ch["models"]).T.reset_index(names="model")),
        shap_chart=_chart(
            px.bar(
                p("churn/shap_global.parquet").sort_values("mean_abs_shap"),
                x="mean_abs_shap",
                y="feature",
                orientation="h",
                title="Churn drivers (mean |SHAP|)",
            )
        ),
        campaign=_table(p("churn/campaign.parquet"), 0),
        nlp_table=_table(p("nlp/metrics.parquet")),
        topics=_table(p("topics/topics.parquet")[["label", "reviews", "share", "keywords"]], 2),
    )
    out = root / "report.html"
    out.write_text(html, encoding="utf-8")
    return out
