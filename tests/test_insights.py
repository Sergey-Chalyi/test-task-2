"""Tests for sentiment, keyword extraction and actionable insights."""

from app.insights import (
    build_insights,
    extract_keywords,
    score_sentiment,
)
from app.metrics import compute_metrics


def test_score_sentiment_positive():
    label, score = score_sentiment("I absolutely love this, it is fantastic!")
    assert label == "positive"
    assert score > 0


def test_score_sentiment_negative():
    label, score = score_sentiment("Terrible, it crashes and I hate it.")
    assert label == "negative"
    assert score < 0


def test_score_sentiment_empty_is_neutral():
    assert score_sentiment("") == ("neutral", 0.0)


def test_extract_keywords_finds_complaints():
    texts = [
        "crashes constantly on startup",
        "keeps crashing and freezing",
        "too many ads everywhere",
        "ads ads ads so annoying",
    ]
    keywords = [k.keyword for k in extract_keywords(texts, top_n=10)]
    assert any("crash" in k for k in keywords)
    assert any("ads" in k for k in keywords)


def test_extract_keywords_empty_input():
    assert extract_keywords([]) == []
    assert extract_keywords(["", "   "]) == []


def test_build_insights_end_to_end(sample_reviews):
    metrics = compute_metrics(sample_reviews)
    insights = build_insights(metrics, sample_reviews)

    counts = insights.sentiment.counts
    assert counts["positive"] + counts["neutral"] + counts["negative"] == 10
    assert counts["negative"] >= 1

    # Negative reviews mention crashes / ads -> keywords + actionable themes.
    assert insights.negative_keywords
    assert insights.actionable_insights
    joined = " ".join(insights.actionable_insights).lower()
    assert "stability" in joined or "ads" in joined or "monetisation" in joined


def test_sentiment_percentages_sum_to_100(sample_reviews):
    metrics = compute_metrics(sample_reviews)
    insights = build_insights(metrics, sample_reviews)
    assert round(sum(insights.sentiment.percentages.values()), 2) == 100.0
