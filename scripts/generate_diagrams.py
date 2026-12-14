"""Writes docs/diagrams/architecture.drawio (9 pages). Run: python scripts/generate_diagrams.py
Export: draw.io -x -f png -p <page, from 1> -o docs/diagrams/<n>.png docs/diagrams/architecture.drawio
"""

import pathlib
from xml.sax.saxutils import escape

OUT = pathlib.Path(__file__).resolve().parent.parent / "docs" / "diagrams" / "architecture.drawio"

# One color meaning on every page
OURS = "#1971C2"  # built in this repo
EXT = "#E8590C"  # outside systems and people's tools
DATA = "#2B8A3E"  # data stores, queues, caches
INFRA = "#495057"  # hosting, CI, network
RED = "#C92A2A"  # failure path
GREY = "#868E96"
FILL = {OURS: "#E7F5FF", EXT: "#FFF4E6", DATA: "#EBFBEE", INFRA: "#F1F3F5", RED: "#FFF5F5"}

# AWS architecture icon colors (official categories)
AWS_COMPUTE = "#ED7100"
AWS_DB = "#C925D1"
AWS_STORAGE = "#7AA116"
AWS_NET = "#8C4FFF"
AWS_SEC = "#DD344C"
AWS_MGMT = "#E7157B"
AWS_APP = "#E7157B"


class Page:
    def __init__(self, key, name, w=1500, h=900):
        self.key, self.name, self.w, self.h = key, name, w, h
        self.cells, self.n = [], 1

    def id(self):
        self.n += 1
        return f"{self.key}{self.n}"

    def add(self, style, value="", x=0, y=0, w=120, h=60, parent="1", edge=False, src=None, tgt=None, points=None):
        cid = self.id()
        a = f'id="{cid}" value="{escape(value, {chr(34): "&quot;"})}" style="{style}" parent="{parent}"'
        if edge:
            a += ' edge="1"' + (f' source="{src}"' if src else "") + (f' target="{tgt}"' if tgt else "")
            pts = ""
            if points:
                pts = '<Array as="points">' + "".join(f'<mxPoint x="{px}" y="{py}"/>' for px, py in points) + "</Array>"
            geo = f'<mxGeometry relative="1" as="geometry">{pts}</mxGeometry>'
        else:
            a += ' vertex="1"'
            geo = f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/>'
        self.cells.append(f"<mxCell {a}>{geo}</mxCell>")
        return cid

    def title(self, text, sub=""):
        self.add("text;html=1;fontSize=20;fontStyle=1;align=left;verticalAlign=middle;", text, 40, 16, 1000, 32)
        if sub:
            self.add("text;html=1;fontSize=12;fontColor=#495057;align=left;verticalAlign=middle;", sub, 40, 46, 1300, 22)

    def box(self, label, x, y, w, h, color, bold=False, size=12):
        return self.add(
            f"rounded=1;arcSize=8;html=1;whiteSpace=wrap;fillColor={FILL.get(color, '#FFFFFF')};strokeColor={color};"
            f"strokeWidth=1.5;fontSize={size};{'fontStyle=1;' if bold else ''}",
            label, x, y, w, h,
        )

    def db(self, label, x, y, w=120, h=74, color=DATA):
        return self.add(
            f"shape=cylinder3;boundedLbl=1;backgroundOutline=1;size=10;html=1;whiteSpace=wrap;fillColor={FILL[color]};"
            f"strokeColor={color};strokeWidth=1.5;fontSize=11;",
            label, x, y, w, h,
        )

    def queue(self, label, x, y, w=150, h=48):
        return self.add(
            f"shape=mxgraph.basic.layered_rect;dx=8;html=1;whiteSpace=wrap;fillColor={FILL[DATA]};strokeColor={DATA};"
            "strokeWidth=1.5;fontSize=11;",
            label, x, y, w, h,
        )

    def redis(self, label, x, y, size=54):
        # Official Redis logo shape from the draw.io "mscae" / "cisco" set is not stable; use the AWS ElastiCache icon.
        return self.aws("elasticache_for_redis", label, x, y, AWS_DB, size)

    def group(self, label, x, y, w, h, color, dashed=True):
        return self.add(
            f"rounded=1;arcSize=3;html=1;fillColor=none;{'dashed=1;' if dashed else ''}strokeColor={color};strokeWidth=2;"
            f"verticalAlign=top;align=left;spacingLeft=10;spacingTop=4;fontStyle=1;fontColor={color};fontSize=12;",
            label, x, y, w, h,
        )

    def aws_group(self, kind, label, x, y, w, h, stroke, dashed=False):
        icons = {"cloud": "group_aws_cloud_alt", "region": "group_region", "vpc": "group_vpc2",
                 "public": "group_security_group", "private": "group_security_group", "az": None}
        icon = icons.get(kind)
        style = (
            f"points=[];outlineConnect=0;html=1;whiteSpace=wrap;fontSize=12;fontStyle=1;container=1;collapsible=0;"
            f"recursiveResize=0;shape=mxgraph.aws4.group;grIcon=mxgraph.aws4.{icon};strokeColor={stroke};fillColor=none;"
            f"verticalAlign=top;align=left;spacingLeft=30;fontColor={stroke};{'dashed=1;' if dashed else 'dashed=0;'}"
            if icon else
            f"rounded=0;html=1;fillColor=none;dashed=1;strokeColor={stroke};verticalAlign=top;align=center;fontColor={stroke};fontSize=12;fontStyle=1;"
        )
        return self.add(style, label, x, y, w, h)

    def aws(self, res, label, x, y, color, size=54):
        return self.add(
            f"sketch=0;outlineConnect=0;fontColor=#232F3E;gradientColor=none;fillColor={color};strokeColor=#ffffff;dashed=0;"
            f"verticalLabelPosition=bottom;verticalAlign=top;align=center;html=1;fontSize=11;fontStyle=0;aspect=fixed;"
            f"shape=mxgraph.aws4.resourceIcon;resIcon=mxgraph.aws4.{res};labelBackgroundColor=#FFFFFF;",
            label, x, y, size, size,
        )

    def person(self, label, x, y):
        return self.add(
            "shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;html=1;outlineConnect=0;fontSize=12;"
            "strokeColor=#343A40;fillColor=#FFFFFF;",
            label, x, y, 30, 56,
        )

    def arrow(self, s, t, label="", color=GREY, dashed=False, points=None, both=False):
        return self.add(
            f"edgeStyle=orthogonalEdgeStyle;rounded=1;html=1;endArrow=block;endFill=1;strokeColor={color};strokeWidth=1.5;"
            f"fontSize=10;labelBackgroundColor=#FFFFFF;{'dashed=1;' if dashed else ''}{'startArrow=block;startFill=1;' if both else ''}",
            label, edge=True, src=s, tgt=t, points=points,
        )

    def line(self, s, t, label=""):
        return self.add(f"endArrow=none;html=1;strokeColor={GREY};fontSize=10;labelBackgroundColor=#FFFFFF;", label, edge=True, src=s, tgt=t)

    def text(self, label, x, y, w=300, h=24, size=11, bold=False, color="#212529", align="left"):
        return self.add(
            f"text;html=1;whiteSpace=wrap;align={align};verticalAlign=middle;fontSize={size};fontColor={color};"
            f"{'fontStyle=1;' if bold else ''}",
            label, x, y, w, h,
        )

    def legend(self, x, y):
        self.text("Legend", x, y, 120, 20, 12, True)
        for i, (c, t) in enumerate([(OURS, "Built in this repo"), (EXT, "Outside system / user tool"),
                                    (DATA, "Data store / queue / cache"), (INFRA, "Hosting / CI / network"),
                                    (RED, "Failure path")]):
            self.add(f"rounded=1;html=1;fillColor={FILL[c]};strokeColor={c};strokeWidth=1.5;", "", x, y + 26 + i * 22, 16, 14)
            self.text(t, x + 24, y + 21 + i * 22, 190, 22, 11)

    def table(self, title, fields, x, y, color=DATA, w=240):
        h = 26 + 16 * len(fields)
        cid = self.add(
            f"swimlane;fontStyle=1;startSize=26;fillColor={FILL.get(color, '#fff')};strokeColor={color};html=1;fontSize=12;",
            title, x, y, w, h,
        )
        self.add("text;html=1;align=left;verticalAlign=top;spacingLeft=6;fontSize=10;whiteSpace=wrap;",
                 "<br>".join(fields), 0, 26, w, h - 26, parent=cid)
        return cid

    def az(self, path, label, x, y, size=50):
        return self.add(
            f"image;aspect=fixed;html=1;points=[];align=center;fontSize=11;image=img/lib/azure2/{path}.svg;"
            "verticalLabelPosition=bottom;verticalAlign=top;labelBackgroundColor=#FFFFFF;",
            label, x, y, size, size,
        )

    def phone(self, label, x, y, color=OURS):
        return self.add(
            f"shape=mxgraph.android.phone2;strokeWidth=2;html=1;fillColor={FILL[color]};strokeColor={color};"
            "verticalLabelPosition=bottom;verticalAlign=top;fontSize=11;whiteSpace=wrap;",
            label, x, y, 50, 90,
        )

    def state(self, label, x, y, color=OURS, w=150, h=50):
        return self.add(
            f"rounded=1;arcSize=30;html=1;whiteSpace=wrap;fillColor={FILL[color]};strokeColor={color};fontSize=11;",
            label, x, y, w, h,
        )

    def dot(self, x, y):
        return self.add("ellipse;html=1;fillColor=#212529;strokeColor=none;", "", x, y, 20, 20)

    def xml(self):
        edges = [c for c in self.cells if 'edge="1"' in c]
        others = [c for c in self.cells if 'edge="1"' not in c]
        body = '<mxCell id="0"/><mxCell id="1" parent="0"/>' + "".join(edges + others)
        return (
            f'<diagram id="{self.key}" name="{escape(self.name)}"><mxGraphModel dx="{self.w}" dy="{self.h}" grid="1" gridSize="10" '
            f'guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="{self.w}" '
            f'pageHeight="{self.h}" math="0" shadow="0"><root>{body}</root></mxGraphModel></diagram>'
        )


pages = []


def gcp(p, icon, label, x, y, size=56):
    """Official Google Cloud icon (draw.io gcp2 library)."""
    return p.add(f"sketch=0;outlineConnect=0;html=1;fillColor=#4285F4;strokeColor=none;dashed=0;verticalLabelPosition=bottom;"
                 f"verticalAlign=top;align=center;fontSize=11;fontColor=#424242;aspect=fixed;shape=mxgraph.gcp2.{icon};"
                 "labelBackgroundColor=#FFFFFF;", label, x, y, size, size)


# ---------- 1. Context ----------
p = Page("ctx", "1 System context", 1400, 760)
p.title("System context (C4 level 1)", "shopml: ecommerce analytics, models and a scoring API on public data")
an = p.person("Analyst", 70, 150)
mk = p.person("Marketing", 70, 330)
sp_ = p.person("Support lead", 70, 510)
sys_ = p.box("<b>shopml</b><br>pipeline, models, report,<br>scoring API, app", 320, 300, 260, 110, OURS)
p.group("Public data (pinned, SHA-256 checked)", 700, 90, 330, 330, EXT)
ol = p.box("<b>Olist GitHub</b><br>orders, reviews (Brazil)", 730, 130, 270, 56, EXT)
uc = p.box("<b>UCI Online Retail II</b><br>UK transactions", 730, 220, 270, 56, EXT)
os_ = p.box("<b>OSF: ASOS experiments</b><br>78 A/B tests", 730, 310, 270, 56, EXT)
hf = p.box("<b>Hugging Face Hub</b><br>MiniLM, DistilBERT weights", 730, 470, 270, 56, EXT)
gh = p.box("<b>GitHub Actions</b><br>tests, sample pipeline, images", 320, 560, 260, 60, INFRA)
gc = p.box("<b>Google Cloud Run</b><br>API + app (Terraform)", 730, 580, 270, 60, INFRA)
p.arrow(an, sys_, "runs pipeline, reads report")
p.arrow(mk, sys_, "churn list + reasons")
p.arrow(sp_, sys_, "complaint themes, score reviews")
p.arrow(sys_, ol, "HTTPS download")
p.arrow(sys_, uc, "")
p.arrow(sys_, os_, "")
p.arrow(sys_, hf, "model weights")
p.arrow(gh, sys_, "builds, tests")
p.arrow(sys_, gc, "deploys images", dashed=True)
p.legend(1150, 520)
pages.append(p)

# ---------- 2. Containers ----------
p = Page("cnt", "2 Containers", 1500, 820)
p.title("Containers (C4 level 2)", "Batch pipeline writes artifacts; API and app read them")
p.group("Batch (uv run shopml run)", 40, 90, 620, 640, OURS)
fe = p.box("<b>fetch</b><br>8 files, SHA-256, retry", 70, 130, 260, 56, OURS)
pr = p.box("<b>prepare</b><br>pandera contracts -> parquet", 370, 130, 260, 56, OURS)
raw = p.db("data/raw", 120, 230, 120, 70)
proc = p.db("data/processed<br>4 parquet tables", 410, 225, 160, 80)
st = p.box("<b>stages</b><br>stats, abtest, forecast,<br>churn, nlp, topics", 70, 370, 260, 80, OURS)
rp = p.box("<b>report</b><br>Jinja2 + Plotly HTML", 370, 380, 260, 60, OURS)
art = p.db("artifacts/<br>models, metrics, SHAP,<br>forecast, manifest", 230, 520, 200, 110)
p.arrow(fe, raw, "1")
p.arrow(raw, pr, "2", points=[(300, 265), (300, 205), (500, 205)])
p.arrow(pr, proc, "3")
p.arrow(proc, st, "4", points=[(490, 340), (200, 340)])
p.arrow(st, art, "5 joblib, parquet, json")
p.arrow(art, rp, "6", points=[(500, 575)])
p.group("Serving (docker compose / Cloud Run)", 740, 90, 720, 640, INFRA)
api = p.box("<b>scoring API</b> :8000<br>FastAPI, 2 uvicorn workers<br>churn + SHAP, sentiment, forecast", 780, 150, 300, 80, OURS)
app = p.box("<b>app</b> :8501<br>Streamlit, 5 tabs", 1180, 150, 250, 80, OURS)
prom = p.box("<b>Prometheus</b> :9090<br>scrapes /metrics every 5 s", 780, 330, 300, 60, INFRA)
graf = p.box("<b>Grafana</b> :3001<br>RPS, p95, errors, items scored", 1180, 330, 250, 60, INFRA)
cli = p.person("Client / k6", 900, 520)
p.arrow(art, api, "baked into image", dashed=True, points=[(700, 575), (700, 190)])
p.arrow(app, api, "POST /v1/sentiment")
p.arrow(prom, api, "GET /metrics")
p.arrow(graf, prom, "PromQL")
p.arrow(cli, api, "HTTPS JSON", points=[(980, 470), (980, 240)])
p.legend(1250, 560)
pages.append(p)

# ---------- 3. Deployment ----------
p = Page("dep", "3 Cloud deployment", 1500, 820)
p.title("Cloud deployment (Google Cloud, Terraform)", "Validated in CI, not applied. Both services scale to zero.")
p.group("Google Cloud project, region europe-west1", 40, 90, 1100, 680, INFRA)
ar = gcp(p, "container_registry", "Artifact Registry<br>shopml (keep last 10)", 120, 170)
run_api = gcp(p, "cloud_run", "Cloud Run: shopml-api<br>private, 0-5 instances<br>1 vCPU, 1 GiB, concurrency 40", 520, 170, 64)
run_app = gcp(p, "cloud_run", "Cloud Run: shopml-app<br>public, 0-3 instances<br>session affinity", 520, 500, 64)
sa_api = gcp(p, "cloud_iam", "SA shopml-api", 860, 170)
sa_app = gcp(p, "cloud_iam", "SA shopml-app<br>roles/run.invoker on API", 860, 650)
user = p.person("Browser", 1250, 500)
ci = p.box("<b>GitHub Actions</b><br>build, Trivy, push", 1200, 160, 220, 60, INFRA)
p.arrow(ci, ar, "1 docker push", points=[(1310, 120), (148, 120)])
p.arrow(ar, run_api, "2 pull image")
p.arrow(ar, run_app, "", points=[(148, 532)])
p.arrow(user, run_app, "3 HTTPS")
p.arrow(run_app, run_api, "4 ID token, HTTPS", color=OURS)
p.line(run_api, sa_api, "runs as")
p.line(run_app, sa_app, "runs as")
p.text("API ingress open but IAM-only:<br>unauthenticated calls get 403", 600, 380, 300, 40, 11, color=RED)
p.legend(1200, 620)
pages.append(p)

# ---------- 4. Data flow ----------
p = Page("df", "4 Data flow", 1500, 780)
p.title("Data flow", "Raw files to models, metrics and served answers")
items = [("Olist CSV x6<br>(GitHub, pinned commit)", EXT), ("UCI xlsx in zip", EXT), ("ASOS parquet (OSF)", EXT)]
ids = [p.box(t, 40, 120 + i * 110, 210, 60, c) for i, (t, c) in enumerate(items)]
chk = p.box("<b>checksum + retry</b><br>bad file deleted", 300, 230, 200, 64, OURS)
con = p.box("<b>contracts</b><br>drop untestable rows,<br>log counts", 550, 230, 200, 70, OURS)
tabs = p.db("orders 96,478<br>reviews 42,293<br>retail 779,425<br>asos 23,366", 800, 205, 170, 120)
for i in ids:
    p.arrow(i, chk)
p.arrow(chk, con)
p.arrow(con, tabs)
outs = [("A/B: 381 tests, BH", 1060, 100), ("forecast: 28 days + interval", 1060, 190), ("churn: model + SHAP", 1060, 280), ("sentiment + 10 topics", 1060, 370)]
oid = [p.box(t, x, y, 220, 50, OURS) for t, x, y in outs]
for o, (_, _, y) in zip(oid, outs):
    p.arrow(tabs, o, "", points=[(1010, 265), (1010, y + 25)])
art = p.db("artifacts/", 1340, 230, 120, 80)
for o, (_, _, y) in zip(oid, outs):
    p.arrow(o, art, "", points=[(1310, y + 25), (1310, 270)])
api_b = p.box("<b>API</b>: churn/score, sentiment, forecast (cache-control 1 h)", 1060, 520, 400, 50, OURS)
app_b = p.box("<b>app</b> and <b>report.html</b>", 1060, 610, 400, 50, OURS)
p.arrow(art, api_b, "3 artifacts in image", points=[(1400, 480), (1260, 480)])
p.arrow(art, app_b, "", points=[(1480, 270), (1480, 635)])
p.text("Stage skipped when its input hash is unchanged (manifest.json)", 40, 470, 600, 22, 11)
p.legend(40, 560)
pages.append(p)

# ---------- 5. Sequence ----------
p = Page("seq", "5 Sequence", 1500, 860)
p.title("Sequence: score customers for churn", "Happy path in black, failure paths in red")
cols = [("Client (app, CRM)", EXT), ("FastAPI + middleware", OURS), ("Pydantic DTOs", OURS), ("XGBoost + SHAP", OURS), ("Prometheus", INFRA)]
xs = []
for i, (n, c) in enumerate(cols):
    x = 80 + i * 270
    xs.append(x + 90)
    p.box(f"<b>{n}</b>", x, 90, 180, 40, c)
    p.add(f"line;strokeWidth=1;direction=south;html=1;dashed=1;strokeColor={GREY};", "", x + 89, 130, 2, 700)


def msg(a, b, label, y, color="#212529"):
    p.add(f"endArrow=block;endFill=1;html=1;strokeColor={color};fontSize=10;labelBackgroundColor=#FFFFFF;fontColor={color};", label, edge=True)
    p.cells[-1] = p.cells[-1].replace('<mxGeometry relative="1" as="geometry"></mxGeometry>',
        f'<mxGeometry relative="1" as="geometry"><mxPoint x="{xs[a]}" y="{y}" as="sourcePoint"/><mxPoint x="{xs[b]}" y="{y}" as="targetPoint"/></mxGeometry>')


msg(0, 1, "POST /v1/churn/score (up to 500 customers), x-request-id", 170)
msg(1, 2, "validate: types, ranges, no extra fields", 210)
msg(2, 1, "ChurnRequest", 245)
msg(1, 3, "predict_proba + TreeExplainer.shap_values", 285)
msg(3, 1, "probabilities, SHAP per feature", 320)
msg(1, 0, "200: score, risk band, top 3 reasons (season excluded)", 360)
msg(1, 4, "request count + latency by route template", 400)
# Transparent frame: draw.io paints vertices over edges, so a filled box would hide the red arrows.
p.add(f"rounded=1;arcSize=4;html=1;whiteSpace=wrap;fillColor=none;strokeColor={RED};strokeWidth=1.5;fontSize=12;align=left;verticalAlign=top;spacingLeft=12;spacingTop=6;",
      "<b>alt: failures</b>", 60, 450, 1340, 330)
msg(2, 0, "422 application/problem+json: field, message, request_id", 510, RED)
msg(1, 0, "404 problem+json; metrics label 'unmatched' (no new series)", 560, RED)
p.text("Startup: artifacts missing -> lifespan raises -> /health never 200 -> container not marked healthy;", 100, 620, 1200, 22, 11, color=RED)
p.text("Cloud Run keeps serving the previous revision (startup probe, 20 x 3 s).", 100, 645, 1200, 22, 11, color=RED)
p.text("Overload: Cloud Run caps 40 concurrent requests per instance and adds instances up to 5; beyond that clients get 429.", 100, 690, 1200, 22, 11, color=RED)
pages.append(p)

# ---------- 6. Use cases ----------
p = Page("uc", "6 Use cases", 1400, 760)
p.title("Use cases")
an = p.person("Analyst", 80, 160)
mk = p.person("Marketing", 80, 380)
sp_ = p.person("Support lead", 80, 580)
eng = p.person("Engineer", 1260, 360)
p.group("shopml", 260, 90, 880, 640, OURS)
ucs = [("Run the pipeline (full or --sample)", 300, 120), ("Read report: A/B results, forecast accuracy", 300, 200),
       ("Check a test for peeking and false wins", 300, 280), ("Export top-decile churn list", 300, 370),
       ("See why a customer is at risk (SHAP)", 300, 450), ("See complaint themes", 300, 560), ("Score a review", 300, 640),
       ("Deploy with Terraform", 740, 300), ("Watch RPS, p95, errors in Grafana", 740, 390), ("Load test with k6", 740, 480)]
ids = [p.add(f"ellipse;html=1;whiteSpace=wrap;fillColor={FILL[OURS]};strokeColor={OURS};fontSize=11;", t, x, y, 330, 56) for t, x, y in ucs]
for i in range(3):
    p.line(an, ids[i])
for i in (3, 4):
    p.line(mk, ids[i])
for i in (5, 6):
    p.line(sp_, ids[i])
for i in (7, 8, 9):
    p.line(eng, ids[i])
pages.append(p)

# ---------- 7. Modules ----------
p = Page("mod", "7 Modules", 1600, 820)
p.title("Modules (src/shopml)", "Analysis modules know nothing about HTTP; the API imports only feature names and the sentiment model class")
def cls(name, fields, x, y, color=OURS, w=250):
    return p.table(name, fields, x, y, color, w)
cf = cls("config", ["ROOT, RAW, PROCESSED, ARTIFACTS", "SOURCES: url, sha256, license"], 40, 100, INFRA)
fe = cls("data.fetch", ["fetch_one(src): idempotent", "ChecksumError"], 40, 230)
pr = cls("data.prepare", ["ORDERS, REVIEWS, RETAIL, ASOS", "(pandera contracts)", "prepare_all()"], 40, 360)
mods = [
    ("stats", ["overview, delay_buckets", "late_vs_on_time"]),
    ("abtest", ["welch_z, mde, srm_p", "benjamini_hochberg", "analyse, peeking"]),
    ("forecast", ["seasonal_naive, prophet, xgb", "backtest, conformal_halfwidth"]),
    ("churn", ["snapshot(tx, cutoff)", "make_split, models, evaluate"]),
    ("nlp", ["TfidfModel, compare", "topics, label_topic"]),
]
mid = [cls(n, f, 340 + i * 250, 380, OURS, 230) for i, (n, f) in enumerate(mods)]
pl = cls("pipeline", ["STAGES, Context, manifest", "run(stages, sample, force)"], 700, 600, INFRA, 260)
cli_ = cls("cli (typer)", ["fetch, run, report"], 340, 620, INFRA, 230)
rp = cls("report", ["render() -> report.html"], 1060, 620, OURS, 230)
apm = cls("api.main", ["Models (loaded once)", "/v1/churn/score, /v1/sentiment", "/v1/forecast, /metrics, /health"], 840, 100, OURS, 270)
aps = cls("api.schemas", ["CustomerFeatures, ChurnRequest", "ChurnScore, Reason, Problem"], 1160, 100, OURS, 270)
appm = cls("app/streamlit_app.py", ["reads artifacts/", "calls /v1/sentiment"], 500, 100, EXT, 250)
p.arrow(fe, cf, "")
p.arrow(pr, fe, "")
for i, m in enumerate(mid):  # one bus above pipeline, then straight up to each module
    mx = 340 + i * 250 + 115
    p.arrow(pl, m, "", points=[(830, 560), (mx, 560)])
p.arrow(pl, pr, "", points=[(830, 560), (310, 560), (310, 420)])
p.arrow(cli_, pl, "")
p.arrow(rp, pl, "")
p.arrow(apm, aps, "")
p.arrow(apm, mid[3], "FEATURES", dashed=True, points=[(940, 280), (1205, 280)])
p.arrow(apm, mid[4], "TfidfModel", dashed=True, points=[(1060, 320), (1455, 320)])
p.arrow(appm, apm, "HTTP")
pages.append(p)

# ---------- 8. ERD ----------
p = Page("erd", "8 ERD", 1500, 760)
p.title("Processed tables (parquet)", "Contracts in data/prepare.py; derived tables in blue")
oo = p.table("olist_orders", ["<b>order_id</b>", "customer_unique_id", "purchased_at, delivered_at, estimated_at", "items, revenue, freight", "category, state", "review_score, delay_days"], 40, 100, DATA, 300)
orv = p.table("olist_reviews", ["<b>review_id</b>", "<i>order_id</i>", "score 1-5, text", "sentiment, created_at"], 420, 100, DATA, 260)
rt = p.table("retail_tx", ["invoice, stock_code", "quantity, price, amount", "invoiced_at", "<i>customer_id</i>", "country"], 40, 400, DATA, 300)
snap = p.table("churn snapshot (derived)", ["<b>customer_id, cutoff</b>", "recency_days, tenure_days", "invoices_365, amount_365", "invoices_90, amount_90", "avg_gap_days, trend_90, month", "churned (next 90 days)"], 420, 400, OURS, 280)
asos = p.table("asos", ["<b>experiment_id, variant_id,</b>", "<b>metric_id, time_since_start</b>", "count_c/t, mean_c/t", "variance_c/t"], 800, 100, DATA, 280)
res = p.table("abtest results (derived)", ["<b>experiment_id, variant_id, metric_id</b>", "lift_pct, ci_low/high_pct", "p, significant_bh", "mde_pct, srm_ratio"], 800, 400, OURS, 300)
rel = f"edgeStyle=entityRelationEdgeStyle;html=1;endArrow=ERmandOne;startArrow=ERzeroToMany;strokeColor={GREY};"
p.add(rel, edge=True, src=orv, tgt=oo)
p.add(rel, edge=True, src=snap, tgt=rt)
p.add(rel, edge=True, src=res, tgt=asos)
p.legend(1180, 520)
pages.append(p)

# ---------- 9. States ----------
p = Page("st", "9 State machines", 1500, 760)
p.title("State machines", "Top: a pipeline stage. Bottom: reading an A/B test")
s0 = p.dot(40, 205)
pend = p.state("pending", 100, 190)
chk_ = p.state("input hash<br>check", 320, 190)
skip = p.state("skipped<br>(unchanged)", 560, 110, DATA)
runn = p.state("running", 560, 270)
done = p.state("done<br>manifest updated", 800, 270, DATA)
fail = p.state("failed<br>(contract, checksum)", 800, 380, RED)
p.arrow(s0, pend)
p.arrow(pend, chk_)
p.arrow(chk_, skip, "same key", points=[(395, 135)])
p.arrow(chk_, runn, "changed or --force", points=[(395, 295)])
p.arrow(runn, done)
p.arrow(runn, fail, "", color=RED, points=[(635, 405)])
a0 = p.dot(40, 605)
live = p.state("running<br>daily looks", 100, 590)
early = p.state("p<0.05 on a look<br>(225 tests)", 340, 500, EXT)
final = p.state("final checkpoint", 340, 680)
sig = p.state("significant<br>after BH (68)", 600, 620, DATA)
ns = p.state("not significant", 600, 720, INFRA)
fw = p.state("false early win<br>(120 if stopped early)", 600, 500, RED)
p.arrow(a0, live)
p.arrow(live, early, "peek", dashed=True, points=[(175, 525)])
p.arrow(live, final, "planned end", points=[(175, 705)])
p.arrow(early, fw, "stop now", color=RED)
p.arrow(final, sig, "", points=[(520, 705), (520, 645)])
p.arrow(final, ns, "", points=[(520, 705), (520, 745)])
p.legend(1200, 440)
pages.append(p)

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text('<mxfile host="generate_diagrams.py">' + "".join(pg.xml() for pg in pages) + "</mxfile>\n", encoding="utf-8")
print(f"wrote {OUT} ({len(pages)} pages)")
