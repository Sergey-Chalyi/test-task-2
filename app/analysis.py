"""Orchestration layer: collect -> clean -> measure -> derive insights.

Results are cached in-memory per (app_id, country, count) so that the
metrics, insights, download and chart endpoints can share a single
collection pass without hitting the App Store repeatedly.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field

from . import appstore, processing
from .insights import build_insights
from .metrics import compute_metrics
from .schemas import AnalysisResponse, AppInfo, Review

# Cache entries older than this are considered stale.
CACHE_TTL_SECONDS = 15 * 60


@dataclass
class AnalysisResult:
    """Everything produced from one collection pass."""

    app: AppInfo
    reviews: list[Review]
    response: AnalysisResponse
    created_at: float = field(default_factory=time.time)


class _Cache:
    def __init__(self) -> None:
        self._store: dict[str, AnalysisResult] = {}
        self._lock = threading.Lock()

    @staticmethod
    def key(app_id: str, country: str, count: int) -> str:
        return f"{country}:{app_id}:{count}"

    def get(self, key: str) -> AnalysisResult | None:
        with self._lock:
            result = self._store.get(key)
            if result and time.time() - result.created_at <= CACHE_TTL_SECONDS:
                return result
            if result:
                del self._store[key]
            return None

    def set(self, key: str, result: AnalysisResult) -> None:
        with self._lock:
            self._store[key] = result


_cache = _Cache()


def analyze(
    app_id: str | None = None,
    app_name: str | None = None,
    country: str = "us",
    count: int = 100,
    use_cache: bool = True,
) -> AnalysisResult:
    """Run the full pipeline for an app and return a cached-or-fresh result."""

    app = appstore.resolve_app(app_id=app_id, app_name=app_name, country=country)

    cache_key = _Cache.key(app.app_id, country, count)
    if use_cache:
        cached = _cache.get(cache_key)
        if cached is not None:
            return cached

    raw_reviews = appstore.fetch_reviews(app.app_id, country=country, count=count)
    reviews = processing.clean_reviews(raw_reviews)

    metrics = compute_metrics(reviews)
    insights = build_insights(metrics, reviews)

    response = AnalysisResponse(
        app=app,
        metrics=metrics,
        insights=insights,
        reviews_analyzed=len(reviews),
    )
    result = AnalysisResult(app=app, reviews=reviews, response=response)
    _cache.set(cache_key, result)
    return result
