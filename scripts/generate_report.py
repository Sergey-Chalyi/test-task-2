"""Generate a Markdown sample report (with charts) for a chosen app.

Usage:
    python -m scripts.generate_report --app-name "Spotify" --count 100
    python -m scripts.generate_report --app-id 324684580 --country us
"""

from __future__ import annotations

import argparse
import datetime as dt
import pathlib

from app import analysis, visualization
from app.schemas import AnalysisResponse, Review

REPORTS_DIR = pathlib.Path(__file__).resolve().parent.parent / "reports"


def _table(headers: list[str], rows: list[list[str]]) -> str:
    line = "| " + " | ".join(headers) + " |"
    sep = "| " + " | ".join("---" for _ in headers) + " |"
    body = "\n".join("| " + " | ".join(map(str, r)) + " |" for r in rows)
    return "\n".join([line, sep, body])


def _example_reviews(reviews: list[Review], rating_max: int, n: int) -> list[Review]:
    picked = [r for r in reviews if r.rating <= rating_max and r.text]
    return picked[:n]


def _example_positive(reviews: list[Review], n: int) -> list[Review]:
    picked = [r for r in reviews if r.rating >= 4 and r.text]
    return picked[:n]


def build_markdown(
    response: AnalysisResponse, reviews: list[Review], chart_names: dict
) -> str:
    app = response.app
    m = response.metrics
    ins = response.insights
    dist = m.rating_distribution
    today = dt.date.today().isoformat()

    parts: list[str] = []
    parts.append(f"# App Store Review Analysis — {app.name or app.app_id}\n")
    parts.append(
        f"*Generated {today} · {response.reviews_analyzed} reviews · "
        f"store `{app.country}` · app id `{app.app_id}`*\n"
    )
    if app.developer:
        parts.append(f"**Developer:** {app.developer}  ")
    if app.average_user_rating:
        parts.append(f"**Lifetime store rating:** {app.average_user_rating:.2f}/5\n")

    # Metrics
    parts.append("## 1. Rating metrics\n")
    parts.append(
        f"- **Average rating (sample):** {m.average_rating}/5\n"
        f"- **Median rating:** {m.median_rating}/5\n"
        f"- **Reviews analysed:** {m.total_reviews}\n"
    )
    parts.append(
        _table(
            ["Stars", "Count", "Share"],
            [
                [f"{s}★", dist.counts[s], f"{dist.percentages[s]}%"]
                for s in (5, 4, 3, 2, 1)
            ],
        )
        + "\n"
    )
    parts.append(f"![Rating distribution](./{chart_names['ratings']})\n")

    # Sentiment
    parts.append("## 2. Sentiment analysis\n")
    s = ins.sentiment
    parts.append(
        _table(
            ["Sentiment", "Count", "Share"],
            [
                ["Positive", s.counts["positive"], f"{s.percentages['positive']}%"],
                ["Neutral", s.counts["neutral"], f"{s.percentages['neutral']}%"],
                ["Negative", s.counts["negative"], f"{s.percentages['negative']}%"],
            ],
        )
        + "\n"
    )
    parts.append(
        f"*Average VADER compound score: {s.average_compound_score} "
        "(range -1 very negative … +1 very positive).*\n"
    )
    parts.append(f"![Sentiment distribution](./{chart_names['sentiment']})\n")

    # Keywords
    parts.append("## 3. Common themes in negative reviews\n")
    if ins.negative_keywords:
        parts.append(
            _table(
                ["Keyword / phrase", "Reviews", "TF-IDF weight"],
                [[k.keyword, k.count, k.weight] for k in ins.negative_keywords],
            )
            + "\n"
        )
    else:
        parts.append("_No significant negative keywords found._\n")

    parts.append("## 4. Common themes in positive reviews\n")
    if ins.positive_keywords:
        parts.append(
            _table(
                ["Keyword / phrase", "Reviews", "TF-IDF weight"],
                [[k.keyword, k.count, k.weight] for k in ins.positive_keywords[:10]],
            )
            + "\n"
        )
    else:
        parts.append("_No significant positive keywords found._\n")

    # Actionable insights
    parts.append("## 5. Actionable insights\n")
    for i, insight in enumerate(ins.actionable_insights, 1):
        parts.append(f"{i}. {insight}")
    parts.append("")

    # Example reviews
    parts.append("## 6. Illustrative reviews\n")
    parts.append("**Representative negative reviews**\n")
    for r in _example_reviews(reviews, rating_max=2, n=3):
        parts.append(f"> ⭐{r.rating} — *{r.title}*: {r.text}\n")
    parts.append("**Representative positive reviews**\n")
    for r in _example_positive(reviews, n=3):
        parts.append(f"> ⭐{r.rating} — *{r.title}*: {r.text}\n")

    parts.append("---")
    parts.append(
        "*Report produced by the Apple Store Review Analysis API. "
        "Data source: Apple App Store public RSS reviews feed.*"
    )
    return "\n".join(parts)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app-id", help="Numeric App Store id.")
    parser.add_argument("--app-name", help="App name to resolve.")
    parser.add_argument("--country", default="us")
    parser.add_argument("--count", type=int, default=100)
    parser.add_argument(
        "--out", default=None, help="Output markdown path (default reports/sample_report.md)."
    )
    args = parser.parse_args()

    if not args.app_id and not args.app_name:
        parser.error("Provide --app-id or --app-name.")

    result = analysis.analyze(
        app_id=args.app_id,
        app_name=args.app_name,
        country=args.country,
        count=args.count,
    )

    REPORTS_DIR.mkdir(exist_ok=True)
    slug = result.app.app_id
    chart_names = {
        "ratings": f"{slug}_ratings.png",
        "sentiment": f"{slug}_sentiment.png",
    }
    (REPORTS_DIR / chart_names["ratings"]).write_bytes(
        visualization.rating_distribution_chart(
            result.response.metrics,
            title=f"Rating distribution — {result.app.name}",
        )
    )
    (REPORTS_DIR / chart_names["sentiment"]).write_bytes(
        visualization.sentiment_distribution_chart(
            result.response.insights.sentiment,
            title=f"Sentiment — {result.app.name}",
        )
    )

    markdown = build_markdown(result.response, result.reviews, chart_names)
    out_path = pathlib.Path(args.out) if args.out else REPORTS_DIR / "sample_report.md"
    out_path.write_text(markdown, encoding="utf-8")
    print(f"Report written to {out_path}")
    print(f"Charts written to {REPORTS_DIR}")


if __name__ == "__main__":
    main()
