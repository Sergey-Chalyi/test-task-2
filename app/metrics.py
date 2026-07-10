"""Basic rating statistics over a set of reviews."""

from __future__ import annotations

import statistics

from .schemas import Metrics, RatingDistribution, Review


def compute_metrics(reviews: list[Review]) -> Metrics:
    """Compute count, average, median and the rating distribution.

    The distribution always contains all five rating buckets (1-5) so that
    consumers get a stable shape even when some ratings are absent.
    """

    ratings = [r.rating for r in reviews]
    if not ratings:
        raise ValueError("Cannot compute metrics for an empty review set.")

    counts = {star: 0 for star in range(1, 6)}
    for rating in ratings:
        counts[rating] += 1

    total = len(ratings)
    percentages = {
        star: round(counts[star] / total * 100, 2) for star in range(1, 6)
    }

    return Metrics(
        total_reviews=total,
        average_rating=round(statistics.fmean(ratings), 2),
        median_rating=float(statistics.median(ratings)),
        rating_distribution=RatingDistribution(
            counts=counts, percentages=percentages
        ),
    )
