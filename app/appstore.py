"""Collect reviews and app metadata from the Apple App Store.

Two public Apple endpoints are used, neither of which requires an API key:

* the customer-reviews RSS feed (returned as JSON), and
* the iTunes Search / Lookup APIs used to resolve app names and metadata.

The module is deliberately defensive: the RSS payload shape varies (the first
entry is sometimes app metadata rather than a review), pages can be missing,
and the network can fail. All of those cases are handled gracefully.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Optional

import requests

from . import config
from .schemas import AppInfo, Review

logger = logging.getLogger(__name__)


class AppStoreError(Exception):
    """Base class for collection errors."""


class AppNotFoundError(AppStoreError):
    """Raised when an app cannot be resolved from the supplied identifier."""


class NoReviewsError(AppStoreError):
    """Raised when an app exists but has no retrievable reviews."""


def _session() -> requests.Session:
    session = requests.Session()
    session.headers.update({"User-Agent": config.USER_AGENT})
    return session


def _get_json(session: requests.Session, url: str, params: Optional[dict] = None) -> Any:
    """GET a URL and parse JSON, retrying transient failures."""

    last_error: Optional[Exception] = None
    for attempt in range(1, config.HTTP_RETRIES + 1):
        try:
            response = session.get(url, params=params, timeout=config.HTTP_TIMEOUT)
            response.raise_for_status()
            if not response.content:
                return None
            return response.json()
        except (requests.RequestException, ValueError) as exc:
            last_error = exc
            logger.warning("Request to %s failed (attempt %s): %s", url, attempt, exc)
            if attempt < config.HTTP_RETRIES:
                time.sleep(0.5 * attempt)  # simple linear backoff
    raise AppStoreError(f"Failed to fetch {url}: {last_error}")


# --- App resolution ------------------------------------------------------


def search_app(name: str, country: str = config.DEFAULT_COUNTRY) -> AppInfo:
    """Resolve a human-readable app name to its App Store metadata."""

    if not name or not name.strip():
        raise AppNotFoundError("An app name must be provided.")

    session = _session()
    data = _get_json(
        session,
        config.SEARCH_URL,
        params={
            "term": name.strip(),
            "entity": "software",
            "limit": 1,
            "country": country,
        },
    )
    results = (data or {}).get("results") or []
    if not results:
        raise AppNotFoundError(f"No App Store app found for name '{name}'.")
    return _app_info_from_lookup(results[0], country)


def lookup_app(app_id: str, country: str = config.DEFAULT_COUNTRY) -> AppInfo:
    """Fetch metadata for a known numeric app id."""

    if not str(app_id).strip().isdigit():
        raise AppNotFoundError(f"'{app_id}' is not a valid numeric App Store id.")

    session = _session()
    data = _get_json(
        session,
        config.LOOKUP_URL,
        params={"id": str(app_id).strip(), "country": country},
    )
    results = (data or {}).get("results") or []
    if not results:
        raise AppNotFoundError(f"No App Store app found for id '{app_id}'.")
    return _app_info_from_lookup(results[0], country)


def resolve_app(
    app_id: Optional[str] = None,
    app_name: Optional[str] = None,
    country: str = config.DEFAULT_COUNTRY,
) -> AppInfo:
    """Resolve an app from either an id or a name (id takes precedence)."""

    if app_id:
        return lookup_app(app_id, country)
    if app_name:
        return search_app(app_name, country)
    raise AppNotFoundError("Provide either 'app_id' or 'app_name'.")


def _app_info_from_lookup(result: dict, country: str) -> AppInfo:
    return AppInfo(
        app_id=str(result.get("trackId")),
        name=result.get("trackName"),
        developer=result.get("artistName"),
        average_user_rating=result.get("averageUserRating"),
        country=country,
    )


# --- Review collection ---------------------------------------------------


def _parse_entry(entry: dict) -> Optional[Review]:
    """Convert a raw RSS entry into a Review, or None if it is not a review.

    The App Store RSS feed occasionally includes a leading entry describing
    the app itself; such entries lack an 'im:rating' field and are skipped.
    """

    if "im:rating" not in entry:
        return None
    try:
        rating = int(entry["im:rating"]["label"])
    except (KeyError, TypeError, ValueError):
        return None
    if not 1 <= rating <= 5:
        return None

    def label(field: str) -> str:
        value = entry.get(field)
        if isinstance(value, dict):
            return value.get("label", "") or ""
        return ""

    return Review(
        id=label("id") or None,
        author=(entry.get("author", {}).get("name", {}) or {}).get("label"),
        title=label("title"),
        text=label("content"),
        rating=rating,
        version=label("im:version") or None,
        updated=label("updated") or None,
    )


def fetch_reviews(
    app_id: str,
    country: str = config.DEFAULT_COUNTRY,
    count: int = config.DEFAULT_REVIEW_COUNT,
    sort: str = "mostrecent",
) -> list[Review]:
    """Fetch up to ``count`` reviews for an app, paging through the RSS feed.

    Raises:
        NoReviewsError: if the app has no retrievable reviews.
    """

    count = max(1, min(count, config.MAX_REVIEW_COUNT))
    session = _session()
    reviews: list[Review] = []
    seen_ids: set[str] = set()

    for page in range(1, config.MAX_PAGES + 1):
        if len(reviews) >= count:
            break
        url = config.REVIEWS_RSS_URL.format(
            country=country, page=page, app_id=app_id, sort=sort
        )
        try:
            data = _get_json(session, url)
        except AppStoreError as exc:
            # A single failed page should not abort the whole collection.
            logger.warning("Skipping page %s: %s", page, exc)
            continue

        entries = ((data or {}).get("feed") or {}).get("entry") or []
        if not entries:
            break  # No more pages available.

        for entry in entries:
            review = _parse_entry(entry)
            if review is None:
                continue
            if review.id and review.id in seen_ids:
                continue
            if review.id:
                seen_ids.add(review.id)
            reviews.append(review)
            if len(reviews) >= count:
                break

    if not reviews:
        raise NoReviewsError(
            f"No reviews found for app '{app_id}' in store '{country}'."
        )
    return reviews[:count]
