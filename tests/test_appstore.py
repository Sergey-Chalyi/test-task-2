"""Tests for App Store collection: parsing, validation and pagination.

Network access is stubbed so these tests are deterministic and offline.
"""

import pytest

from app import appstore
from app.appstore import (
    AppNotFoundError,
    NoReviewsError,
    _parse_entry,
    fetch_reviews,
    resolve_app,
)


def _entry(rating="5", title="Good", content="Nice app", eid="1"):
    return {
        "im:rating": {"label": rating},
        "title": {"label": title},
        "content": {"label": content},
        "id": {"label": eid},
        "author": {"name": {"label": "someone"}},
        "im:version": {"label": "1.0"},
        "updated": {"label": "2024-01-01"},
    }


def test_parse_entry_valid():
    review = _parse_entry(_entry())
    assert review is not None
    assert review.rating == 5
    assert review.title == "Good"


def test_parse_entry_skips_app_metadata_entry():
    # App metadata entries have no 'im:rating'.
    assert _parse_entry({"title": {"label": "Instagram"}}) is None


def test_parse_entry_rejects_out_of_range_rating():
    assert _parse_entry(_entry(rating="7")) is None
    assert _parse_entry(_entry(rating="notanumber")) is None


def test_lookup_app_rejects_non_numeric_id():
    with pytest.raises(AppNotFoundError):
        appstore.lookup_app("abc")


def test_resolve_app_requires_identifier():
    with pytest.raises(AppNotFoundError):
        resolve_app()


def test_fetch_reviews_paginates(monkeypatch):
    # Two pages of 50 entries each; request 60 -> spans both pages.
    def fake_get_json(session, url, params=None):
        if "page=1" in url:
            return {"feed": {"entry": [_entry(eid=f"a{i}") for i in range(50)]}}
        if "page=2" in url:
            return {"feed": {"entry": [_entry(eid=f"b{i}") for i in range(50)]}}
        return {"feed": {}}

    monkeypatch.setattr(appstore, "_get_json", fake_get_json)
    reviews = fetch_reviews("123", count=60)
    assert len(reviews) == 60


def test_fetch_reviews_deduplicates(monkeypatch):
    def fake_get_json(session, url, params=None):
        # Same ids on every page -> duplicates should be dropped.
        return {"feed": {"entry": [_entry(eid="dup") for _ in range(50)]}}

    monkeypatch.setattr(appstore, "_get_json", fake_get_json)
    reviews = fetch_reviews("123", count=100)
    assert len(reviews) == 1


def test_fetch_reviews_no_reviews_raises(monkeypatch):
    monkeypatch.setattr(appstore, "_get_json", lambda *a, **k: {"feed": {}})
    with pytest.raises(NoReviewsError):
        fetch_reviews("123", count=10)
