"""NLP-driven insights: sentiment, keyword extraction and recommendations.

* Sentiment is computed with VADER, which is well suited to short,
  informal, emoji-adjacent text such as app reviews.
* Keywords are extracted with TF-IDF (unigrams + bigrams) so that terms
  that are distinctive to negative/positive reviews rise to the top.
* Actionable insights are derived by matching the language of negative
  reviews against a small taxonomy of common product problem areas.
"""

from __future__ import annotations

from collections import Counter
from typing import Iterable

from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer

from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

from .processing import combined_text, normalize_for_keywords
from .schemas import (
    Insights,
    KeywordItem,
    Metrics,
    Review,
    SentimentSummary,
)

# Positive/negative cutoffs recommended by the VADER authors.
POSITIVE_THRESHOLD = 0.05
NEGATIVE_THRESHOLD = -0.05

# Generic words that carry little product signal on their own.
_EXTRA_STOPWORDS = {
    "app",
    "apps",
    "application",
    "iphone",
    "ipad",
    "ios",
    "apple",
    "phone",
    "just",
    "dont",
    "doesnt",
    "im",
    "ive",
    "thing",
    "things",
    "way",
    "lot",
    "bit",
    "star",
    "stars",
}
_STOPWORDS = ENGLISH_STOP_WORDS.union(_EXTRA_STOPWORDS)

_analyzer = SentimentIntensityAnalyzer()


# --- Sentiment -----------------------------------------------------------


def score_sentiment(text: str) -> tuple[str, float]:
    """Return a (label, compound_score) pair for a piece of text."""

    if not text or not text.strip():
        return "neutral", 0.0
    compound = _analyzer.polarity_scores(text)["compound"]
    if compound >= POSITIVE_THRESHOLD:
        return "positive", compound
    if compound <= NEGATIVE_THRESHOLD:
        return "negative", compound
    return "neutral", compound


def classify_reviews(reviews: list[Review]) -> list[tuple[Review, str, float]]:
    """Attach a sentiment label and score to every review."""

    classified = []
    for review in reviews:
        label, score = score_sentiment(combined_text(review))
        classified.append((review, label, score))
    return classified


def summarize_sentiment(
    classified: list[tuple[Review, str, float]],
) -> SentimentSummary:
    counts = {"positive": 0, "neutral": 0, "negative": 0}
    scores = []
    for _, label, score in classified:
        counts[label] += 1
        scores.append(score)

    total = len(classified) or 1
    percentages = {k: round(v / total * 100, 2) for k, v in counts.items()}
    avg_compound = round(sum(scores) / len(scores), 4) if scores else 0.0
    return SentimentSummary(
        counts=counts,
        percentages=percentages,
        average_compound_score=avg_compound,
    )


# --- Keyword extraction --------------------------------------------------


def extract_keywords(texts: Iterable[str], top_n: int = 15) -> list[KeywordItem]:
    """Rank the most distinctive keywords/phrases across ``texts``.

    Uses TF-IDF over unigrams and bigrams, summing each term's weight across
    documents. Returns an empty list when there is too little text.
    """

    docs = [normalize_for_keywords(t) for t in texts]
    docs = [d for d in docs if d]
    if not docs:
        return []

    try:
        vectorizer = TfidfVectorizer(
            ngram_range=(1, 2),
            stop_words=list(_STOPWORDS),
            min_df=1,
            max_df=0.9 if len(docs) > 5 else 1.0,
            token_pattern=r"(?u)\b[a-z][a-z]+\b",  # words of 2+ letters
        )
        matrix = vectorizer.fit_transform(docs)
    except ValueError:
        # Empty vocabulary after stop-word removal.
        return []

    terms = vectorizer.get_feature_names_out()
    weights = matrix.sum(axis=0).A1  # summed tf-idf weight per term
    doc_freq = (matrix > 0).sum(axis=0).A1  # documents containing the term

    ranked = sorted(
        zip(terms, weights, doc_freq), key=lambda x: x[1], reverse=True
    )
    return [
        KeywordItem(keyword=term, weight=round(float(w), 4), count=int(df))
        for term, w, df in ranked[:top_n]
    ]


# --- Actionable insights -------------------------------------------------

# A small taxonomy mapping problem areas to the language users use and the
# recommendation to surface when that area dominates negative feedback.
_THEMES: list[dict] = [
    {
        "name": "Stability & bugs",
        "keywords": [
            "crash", "crashes", "crashing", "bug", "bugs", "glitch",
            "freeze", "freezes", "frozen", "error", "broken", "wont open",
            "not working", "loading", "load",
        ],
        "advice": "Prioritise stability: many negative reviews report crashes, "
        "freezes, or errors. Add crash reporting and fix the top offenders.",
    },
    {
        "name": "Performance",
        "keywords": [
            "slow", "lag", "laggy", "lagging", "battery", "drain", "draining",
            "performance", "buffering", "stutter",
        ],
        "advice": "Investigate performance and battery usage — users describe "
        "the app as slow, laggy, or a battery drain.",
    },
    {
        "name": "Login & accounts",
        "keywords": [
            "login", "log in", "sign in", "signin", "password", "account",
            "verification", "verify", "locked", "banned", "suspended", "otp",
        ],
        "advice": "Review the authentication flow — users report problems "
        "signing in, verification failures, or account lockouts.",
    },
    {
        "name": "Ads & monetisation",
        "keywords": [
            "ads", "advert", "advertisement", "subscription", "subscribe",
            "price", "expensive", "paywall", "premium", "refund", "charged",
            "money", "pay",
        ],
        "advice": "Reassess monetisation — complaints centre on intrusive ads, "
        "pricing, or subscription value.",
    },
    {
        "name": "Usability & design",
        "keywords": [
            "confusing", "hard", "difficult", "interface", "design", "layout",
            "update", "new update", "cluttered", "clunky", "ui",
        ],
        "advice": "Revisit recent UI/UX changes — users find the interface "
        "confusing or dislike the latest redesign.",
    },
    {
        "name": "Customer support",
        "keywords": [
            "support", "customer service", "help", "response", "contact",
            "unhelpful", "no reply",
        ],
        "advice": "Improve customer support responsiveness and self-service "
        "help content.",
    },
    {
        "name": "Missing / removed features",
        "keywords": [
            "feature", "features", "missing", "removed", "remove", "bring back",
            "used to", "notification", "notifications",
        ],
        "advice": "Revisit removed or missing functionality — users are asking "
        "for features to be restored or added.",
    },
]


def _count_theme_mentions(negative_texts: list[str]) -> list[tuple[dict, int]]:
    normalized = [normalize_for_keywords(t) for t in negative_texts]
    results = []
    for theme in _THEMES:
        mentions = 0
        for doc in normalized:
            if any(kw in doc for kw in theme["keywords"]):
                mentions += 1
        if mentions:
            results.append((theme, mentions))
    results.sort(key=lambda x: x[1], reverse=True)
    return results


def generate_actionable_insights(
    metrics: Metrics,
    sentiment: SentimentSummary,
    negative_reviews: list[Review],
) -> list[str]:
    """Produce human-readable, prioritised recommendations."""

    insights: list[str] = []
    total = metrics.total_reviews

    # 1. Overall standing.
    avg = metrics.average_rating
    if avg >= 4.5:
        insights.append(
            f"Overall reception is excellent (avg {avg}/5). Focus on retaining "
            "strengths while addressing the small minority of detractors below."
        )
    elif avg >= 3.5:
        insights.append(
            f"Overall reception is positive but mixed (avg {avg}/5). There is "
            "clear room to convert 3-4 star users into promoters."
        )
    else:
        insights.append(
            f"Overall reception is poor (avg {avg}/5). Negative feedback should "
            "be treated as a priority — see the themes below."
        )

    # 2. Share of negative sentiment.
    neg_pct = sentiment.percentages.get("negative", 0.0)
    if neg_pct >= 15:
        insights.append(
            f"{neg_pct}% of reviews express negative sentiment — a meaningful "
            "detractor base worth a dedicated remediation effort."
        )

    # 3. Low-star concentration.
    low_star = (
        metrics.rating_distribution.percentages.get(1, 0.0)
        + metrics.rating_distribution.percentages.get(2, 0.0)
    )
    if low_star >= 20:
        insights.append(
            f"{round(low_star, 2)}% of ratings are 1-2 stars; reducing this "
            "segment would lift the average rating fastest."
        )

    # 4. Thematic drivers of negative feedback.
    negative_texts = [combined_text(r) for r in negative_reviews]
    theme_hits = _count_theme_mentions(negative_texts)
    neg_total = len(negative_reviews) or 1
    for theme, mentions in theme_hits[:4]:
        share = round(mentions / neg_total * 100, 1)
        if mentions >= 2 or share >= 10:
            insights.append(
                f"{theme['name']}: raised in {mentions} negative review(s) "
                f"({share}% of negatives). {theme['advice']}"
            )

    if len(insights) == 1 and total:
        insights.append(
            "No dominant complaint theme emerged; negative feedback is diffuse."
        )
    return insights


# --- Orchestration -------------------------------------------------------


def build_insights(metrics: Metrics, reviews: list[Review]) -> Insights:
    classified = classify_reviews(reviews)
    sentiment = summarize_sentiment(classified)

    negative_reviews = [r for r, label, _ in classified if label == "negative"]
    positive_reviews = [r for r, label, _ in classified if label == "positive"]

    # Fall back to low-rated reviews if VADER finds few negatives, so the
    # keyword/insight sections stay useful.
    if len(negative_reviews) < 3:
        negative_reviews = [r for r in reviews if r.rating <= 2] or negative_reviews

    negative_keywords = extract_keywords(
        [combined_text(r) for r in negative_reviews]
    )
    positive_keywords = extract_keywords(
        [combined_text(r) for r in positive_reviews]
    )

    actionable = generate_actionable_insights(metrics, sentiment, negative_reviews)

    return Insights(
        sentiment=sentiment,
        negative_keywords=negative_keywords,
        positive_keywords=positive_keywords,
        actionable_insights=actionable,
    )
