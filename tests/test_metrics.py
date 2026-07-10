"""Tests for rating metrics."""

import pytest

from app.metrics import compute_metrics
from app.schemas import Review


def test_compute_metrics_basic(sample_reviews):
    metrics = compute_metrics(sample_reviews)
    assert metrics.total_reviews == 10
    # ratings sorted: 1,1,2,2,3,4,4,5,5,5 -> mean 3.2, median (3+4)/2 = 3.5
    assert metrics.average_rating == 3.2
    assert metrics.median_rating == 3.5


def test_distribution_covers_all_buckets(sample_reviews):
    dist = compute_metrics(sample_reviews).rating_distribution
    assert set(dist.counts.keys()) == {1, 2, 3, 4, 5}
    assert dist.counts[5] == 3
    assert dist.counts[1] == 2


def test_percentages_sum_to_100(sample_reviews):
    dist = compute_metrics(sample_reviews).rating_distribution
    assert round(sum(dist.percentages.values()), 2) == 100.0


def test_empty_reviews_raise():
    with pytest.raises(ValueError):
        compute_metrics([])


def test_single_review():
    metrics = compute_metrics([Review(id="1", rating=5, title="", text="great")])
    assert metrics.average_rating == 5.0
    assert metrics.rating_distribution.percentages[5] == 100.0
