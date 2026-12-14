"""Review sentiment (3 classes from 1-5 stars) and complaint topics on Olist reviews (Portuguese)."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.sparse import hstack
from sklearn.feature_extraction.text import CountVectorizer, TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, f1_score

log = logging.getLogger(__name__)

LABELS = ["negative", "neutral", "positive"]
EMBEDDER = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
ZERO_SHOT = "lxyuan/distilbert-base-multilingual-cased-sentiments-student"
SPLIT_AT = "2018-05-01"

# Portuguese function words for topic keywords (sklearn ships English only).
PT_STOP = sorted(
    set(
        [
            "a",
            "o",
            "as",
            "os",
            "um",
            "uma",
            "uns",
            "umas",
            "de",
            "do",
            "da",
            "dos",
            "das",
            "em",
            "no",
            "na",
            "nos",
            "nas",
            "por",
            "pelo",
            "pela",
            "pelos",
            "pelas",
            "para",
            "pra",
            "com",
            "sem",
            "sob",
            "sobre",
            "e",
            "ou",
            "mas",
            "que",
            "se",
            "não",
            "nao",
            "sim",
            "já",
            "ja",
            "muito",
            "muita",
            "muitos",
            "muitas",
            "pouco",
            "mais",
            "menos",
            "bem",
            "mal",
            "tão",
            "tao",
            "também",
            "tambem",
            "só",
            "so",
            "eu",
            "tu",
            "ele",
            "ela",
            "nós",
            "nos",
            "vós",
            "eles",
            "elas",
            "me",
            "te",
            "lhe",
            "meu",
            "minha",
            "meus",
            "minhas",
            "seu",
            "sua",
            "seus",
            "suas",
            "nosso",
            "nossa",
            "isso",
            "isto",
            "aquilo",
            "este",
            "esta",
            "estes",
            "estas",
            "esse",
            "essa",
            "esses",
            "essas",
            "ao",
            "aos",
            "à",
            "às",
            "foi",
            "fui",
            "era",
            "é",
            "e",
            "está",
            "esta",
            "estou",
            "estava",
            "são",
            "sao",
            "ser",
            "ter",
            "tem",
            "tinha",
            "tive",
            "teve",
            "há",
            "ha",
            "vai",
            "vou",
            "fazer",
            "feito",
            "ainda",
            "até",
            "ate",
            "depois",
            "antes",
            "quando",
            "onde",
            "como",
            "porque",
            "pois",
            "então",
            "entao",
            "produto",
            "produtos",
            "loja",
            "compra",
            "comprei",
            "recebi",
            "veio",
            "chegou",
            "pedido",
            "dia",
            "dias",
        ]
    )
)


@dataclass(frozen=True)
class SentimentSplit:
    train: pd.DataFrame
    test: pd.DataFrame


def split(reviews: pd.DataFrame, at: str = SPLIT_AT) -> SentimentSplit:
    t = pd.Timestamp(at)
    return SentimentSplit(
        reviews[reviews["created_at"] < t].reset_index(drop=True),
        reviews[reviews["created_at"] >= t].reset_index(drop=True),
    )


def scores(y: list[str] | np.ndarray, yhat: list[str] | np.ndarray) -> dict[str, float]:
    per = f1_score(y, yhat, labels=LABELS, average=None)
    return {
        "macro_f1": float(f1_score(y, yhat, labels=LABELS, average="macro")),
        "accuracy": float(accuracy_score(y, yhat)),
        **{f"f1_{lab}": float(v) for lab, v in zip(LABELS, per, strict=True)},
    }


class TfidfModel:
    name = "tfidf_logreg"

    def __init__(self) -> None:
        self.word = TfidfVectorizer(
            ngram_range=(1, 2), min_df=2, sublinear_tf=True, strip_accents="unicode", lowercase=True
        )
        self.char = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=3, sublinear_tf=True, lowercase=True)
        self.clf = LogisticRegression(max_iter=3000, alpha=0.25, class_weight="balanced")  # C=4

    def fit(self, texts: list[str], y: list[str]) -> TfidfModel:
        self.clf.fit(hstack([self.word.fit_transform(texts), self.char.fit_transform(texts)]).tocsr(), y)
        return self

    def predict(self, texts: list[str]) -> np.ndarray:
        return self.clf.predict(hstack([self.word.transform(texts), self.char.transform(texts)]).tocsr())

    def predict_proba(self, texts: list[str]) -> np.ndarray:
        return self.clf.predict_proba(hstack([self.word.transform(texts), self.char.transform(texts)]).tocsr())


def embed(texts: list[str], batch_size: int = 128) -> np.ndarray:
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer(EMBEDDER, device="cpu")
    return np.asarray(model.encode(texts, batch_size=batch_size, show_progress_bar=False, normalize_embeddings=True))


class EmbeddingModel:
    name = "minilm_logreg"

    def __init__(self) -> None:
        self.clf = LogisticRegression(max_iter=3000, alpha=0.5, class_weight="balanced")  # C=2

    def fit(self, X: np.ndarray, y: list[str]) -> EmbeddingModel:
        self.clf.fit(X, y)
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        return self.clf.predict(X)


def zero_shot(texts: list[str], batch_size: int = 32) -> np.ndarray:
    """Pretrained multilingual sentiment model, no Olist training data."""
    from transformers import pipeline

    clf = pipeline("text-classification", model=ZERO_SHOT, device=-1, truncation=True, max_length=256)
    out = clf(texts, batch_size=batch_size)
    return np.array([o["label"].lower() for o in out])


def timed(fn, *args):  # type: ignore[no-untyped-def]
    t = time.perf_counter()
    res = fn(*args)
    return res, time.perf_counter() - t


def compare(sp: SentimentSplit) -> tuple[pd.DataFrame, dict[str, object], np.ndarray, np.ndarray]:
    """Train and score the three approaches. Returns metrics, fitted models, and embeddings."""
    tr_text, te_text = sp.train["text"].tolist(), sp.test["text"].tolist()
    ytr, yte = sp.train["sentiment"].tolist(), sp.test["sentiment"].tolist()
    rows, fitted = [], {}

    tfidf, t_fit = timed(TfidfModel().fit, tr_text, ytr)
    pred, t_pred = timed(tfidf.predict, te_text)
    rows.append(
        {
            "model": tfidf.name,
            "trained_on_olist": True,
            "fit_s": t_fit,
            "ms_per_1k": 1000 * t_pred / len(te_text) * 1000,
            **scores(yte, pred),
        }
    )
    fitted[tfidf.name] = tfidf

    Xtr, t_etr = timed(embed, tr_text)
    Xte, t_ete = timed(embed, te_text)
    emb, t_fit = timed(EmbeddingModel().fit, Xtr, ytr)
    pred = emb.predict(Xte)
    rows.append(
        {
            "model": emb.name,
            "trained_on_olist": True,
            "fit_s": t_fit + t_etr,
            "ms_per_1k": 1000 * t_ete / len(te_text) * 1000,
            **scores(yte, pred),
        }
    )
    fitted[emb.name] = emb

    pred, t_zs = timed(zero_shot, te_text)
    rows.append(
        {
            "model": "zero_shot_distilbert",
            "trained_on_olist": False,
            "fit_s": 0.0,
            "ms_per_1k": 1000 * t_zs / len(te_text) * 1000,
            **scores(yte, pred),
        }
    )
    log.info("\n%s", classification_report(yte, pred, labels=LABELS, zero_division=0))
    return pd.DataFrame(rows), fitted, Xtr, Xte


# English labels from transparent keyword rules, so readers without Portuguese can follow.
# Each keyword votes for the rules it matches, weighted by its rank in the topic.
TOPIC_RULES: dict[str, str] = {
    "Counterfeit": r"réplica|falsificad",
    "Cancellation and refund": r"cancel|dinheiro|estorno|devolu|reembols",
    "Defective or poor quality": r"defeito|quebrad|qualidade|funciona|danificad|ruim",
    "Missing items": r"unidade|apenas|faltando|faltou|somente|metade|\bitens\b",
    "Late delivery": r"atraso|prazo|demora",
    "Not delivered yet": r"entregue|rastreamento|aguardando",
    "Wrong or different product": r"\bcor\b|diferente|foto|modelo|errado|tamanho",
    "Mixed, mostly fine": r"\bbom\b|\bboa\b|regular|melhorar|razoável",
}


def label_topic(keywords: str) -> str:
    import re

    words = [w.strip() for w in keywords.split(",")]
    votes = {
        label: sum(len(words) - i for i, w in enumerate(words) if re.search(pat, w))
        for label, pat in TOPIC_RULES.items()
    }
    best = max(votes, key=lambda k: votes[k])
    return best if votes[best] > 0 else "Other"


def topics(texts: list[str], embeddings: np.ndarray, n_topics: int = 10) -> tuple[pd.DataFrame, list[int]]:
    """BERTopic with k-means (every review gets a topic) over precomputed embeddings.

    language="multilingual" keeps accented letters (the English default strips them),
    and reduce_frequent_words damps words that appear in every topic.
    """
    from bertopic import BERTopic
    from bertopic.vectorizers import ClassTfidfTransformer
    from sklearn.cluster import KMeans
    from umap import UMAP

    model = BERTopic(
        language="multilingual",
        umap_model=UMAP(n_neighbors=15, n_components=5, min_dist=0.0, metric="cosine", random_state=7),
        hdbscan_model=KMeans(n_clusters=min(n_topics, max(2, len(texts) // 20)), random_state=7, n_init=10),
        vectorizer_model=CountVectorizer(stop_words=PT_STOP, ngram_range=(1, 2), min_df=3),
        ctfidf_model=ClassTfidfTransformer(reduce_frequent_words=True),
        calculate_probabilities=False,
    )
    ids, _ = model.fit_transform(texts, embeddings)
    info = model.get_topic_info()
    info = info[info["Topic"] != -1].copy()
    info["keywords"] = info["Topic"].map(lambda t: ", ".join(w for w, _ in model.get_topic(t)[:8]))
    info["label"] = info["keywords"].map(label_topic)
    info["share"] = info["Count"] / info["Count"].sum()
    info["example"] = info["Representative_Docs"].map(lambda d: d[0][:160] if isinstance(d, list) and d else "")
    out = info[["Topic", "label", "Count", "share", "keywords", "example"]].rename(
        columns={"Topic": "topic", "Count": "reviews"}
    )
    return out.reset_index(drop=True), list(ids)
