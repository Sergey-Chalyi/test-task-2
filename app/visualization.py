"""Chart generation for rating and sentiment distributions.

Uses the non-interactive Agg backend so charts can be produced on a headless
server. Each function returns PNG bytes, ready to be streamed from the API or
written to disk for the sample report.
"""

from __future__ import annotations

import io

import matplotlib

matplotlib.use("Agg")  # headless-safe; must be set before pyplot import.

import matplotlib.pyplot as plt

from .schemas import Metrics, SentimentSummary

_SENTIMENT_COLORS = {
    "positive": "#2e7d32",
    "neutral": "#9e9e9e",
    "negative": "#c62828",
}
_STAR_COLOR = "#f5a623"


def _fig_to_png(fig) -> bytes:
    buffer = io.BytesIO()
    fig.savefig(buffer, format="png", dpi=120, bbox_inches="tight")
    plt.close(fig)
    buffer.seek(0)
    return buffer.getvalue()


def rating_distribution_chart(metrics: Metrics, title: str = "") -> bytes:
    """Bar chart of how many reviews fall into each star bucket."""

    dist = metrics.rating_distribution
    stars = [1, 2, 3, 4, 5]
    counts = [dist.counts.get(s, 0) for s in stars]

    fig, ax = plt.subplots(figsize=(6, 4))
    bars = ax.bar([f"{s}★" for s in stars], counts, color=_STAR_COLOR)
    ax.set_ylabel("Number of reviews")
    ax.set_title(title or f"Rating distribution (avg {metrics.average_rating}/5)")
    ax.spines[["top", "right"]].set_visible(False)
    for bar, pct in zip(bars, (dist.percentages.get(s, 0) for s in stars)):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height(),
            f"{pct:g}%",
            ha="center",
            va="bottom",
            fontsize=9,
        )
    return _fig_to_png(fig)


def sentiment_distribution_chart(
    sentiment: SentimentSummary, title: str = ""
) -> bytes:
    """Pie chart of positive / neutral / negative review shares."""

    labels = ["positive", "neutral", "negative"]
    values = [sentiment.counts.get(k, 0) for k in labels]
    colors = [_SENTIMENT_COLORS[k] for k in labels]

    # Drop empty categories so the pie chart stays legible.
    filtered = [(lab, v, c) for lab, v, c in zip(labels, values, colors) if v > 0]
    labels, values, colors = zip(*filtered)

    fig, ax = plt.subplots(figsize=(6, 4))
    ax.pie(
        values,
        labels=[lab.capitalize() for lab in labels],
        colors=colors,
        autopct="%1.1f%%",
        startangle=90,
        textprops={"fontsize": 10},
    )
    ax.set_title(title or "Sentiment distribution")
    ax.axis("equal")
    return _fig_to_png(fig)
