"""Shared fixtures and offline sample data for the test suite."""

from __future__ import annotations

import pytest

from app.schemas import Review

# A small, deterministic corpus that exercises every rating bucket and a
# clear positive/negative sentiment split.
SAMPLE_REVIEWS = [
    Review(id="1", author="a", rating=5, title="Love it", text="Amazing app, works great and I use it daily."),
    Review(id="2", author="b", rating=5, title="Perfect", text="Fantastic experience, highly recommend."),
    Review(id="3", author="c", rating=5, title="Great", text="Really smooth and fast, wonderful."),
    Review(id="4", author="d", rating=4, title="Good", text="Solid app but could add more features."),
    Review(id="5", author="e", rating=4, title="Nice", text="Works well most of the time."),
    Review(id="6", author="f", rating=3, title="Okay", text="It is fine, nothing special."),
    Review(id="7", author="g", rating=1, title="Terrible", text="Crashes constantly and the login never works. I hate it."),
    Review(id="8", author="h", rating=1, title="Awful", text="Too many ads, this is a rip off. Crashes on startup."),
    Review(id="9", author="i", rating=2, title="Buggy", text="So many bugs and it freezes. Please fix the crashing."),
    Review(id="10", author="j", rating=2, title="Disappointing", text="The subscription is way too expensive and full of ads."),
]


@pytest.fixture
def sample_reviews() -> list[Review]:
    return [r.model_copy(deep=True) for r in SAMPLE_REVIEWS]


@pytest.fixture(autouse=True)
def clear_analysis_cache():
    """Ensure each test starts with an empty analysis cache."""

    from app import analysis

    analysis._cache._store.clear()
    yield
    analysis._cache._store.clear()
