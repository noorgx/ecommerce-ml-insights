import pandas as pd

from shopml import nlp


def test_topic_labels_follow_keyword_rank() -> None:
    assert nlp.label_topic("atraso entrega, comprados, itens, apenas 01") == "Late delivery"
    assert nlp.label_topic("cor, diferente, foto, original") == "Wrong or different product"
    assert nlp.label_topic("relógio, réplica, falsificado") == "Counterfeit"
    assert nlp.label_topic("xyz, abc") == "Other"


def test_split_is_by_date() -> None:
    df = pd.DataFrame(
        {
            "created_at": pd.to_datetime(["2018-04-30", "2018-05-01", "2018-06-01"]),
            "text": ["a", "b", "c"],
            "sentiment": ["positive"] * 3,
        }
    )
    sp = nlp.split(df)
    assert sp.train["text"].tolist() == ["a"] and sp.test["text"].tolist() == ["b", "c"]


def test_tfidf_model_learns_obvious_sentiment() -> None:
    texts = [
        "ótimo produto chegou rápido",
        "excelente recomendo",
        "péssimo não chegou",
        "horrível quebrado",
        "normal ok",
        "razoável ok",
    ] * 10
    labels = ["positive", "positive", "negative", "negative", "neutral", "neutral"] * 10
    m = nlp.TfidfModel().fit(texts, labels)
    assert list(m.predict(["produto ótimo recomendo", "chegou quebrado péssimo"])) == ["positive", "negative"]


def test_scores_macro_f1() -> None:
    s = nlp.scores(["positive", "negative", "neutral"], ["positive", "negative", "positive"])
    assert s["accuracy"] == 2 / 3 and s["f1_neutral"] == 0.0
