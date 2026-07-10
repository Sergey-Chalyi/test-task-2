"""API-level tests using FastAPI's TestClient with the network stubbed."""

import pytest
from fastapi.testclient import TestClient

from app import appstore
from app.main import app
from app.schemas import AppInfo
from tests.conftest import SAMPLE_REVIEWS

client = TestClient(app)


@pytest.fixture(autouse=True)
def stub_appstore(monkeypatch):
    """Replace live App Store calls with the deterministic sample corpus."""

    def fake_resolve(app_id=None, app_name=None, country="us"):
        return AppInfo(
            app_id=app_id or "999",
            name="Sample App",
            developer="Acme",
            average_user_rating=3.2,
            country=country,
        )

    def fake_fetch(app_id, country="us", count=100, sort="mostrecent"):
        return [r.model_copy(deep=True) for r in SAMPLE_REVIEWS][:count]

    monkeypatch.setattr(appstore, "resolve_app", fake_resolve)
    monkeypatch.setattr(appstore, "fetch_reviews", fake_fetch)


def test_health():
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_collect_reviews():
    resp = client.post("/reviews/collect", json={"app_id": "123", "count": 10})
    assert resp.status_code == 200
    body = resp.json()
    assert body["count"] == 10
    assert len(body["reviews"]) == 10
    assert body["app"]["app_id"] == "123"


def test_collect_requires_identifier():
    resp = client.post("/reviews/collect", json={"count": 10})
    assert resp.status_code == 422


def test_analysis_structure():
    resp = client.get("/analysis", params={"app_id": "123", "count": 10})
    assert resp.status_code == 200
    body = resp.json()
    assert body["metrics"]["average_rating"] == 3.2
    assert set(body["insights"].keys()) >= {
        "sentiment",
        "negative_keywords",
        "actionable_insights",
    }
    assert body["reviews_analyzed"] == 10


def test_analysis_requires_identifier():
    resp = client.get("/analysis")
    assert resp.status_code == 422


def test_download_json():
    resp = client.get(
        "/reviews/download", params={"app_id": "123", "count": 10, "format": "json"}
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("application/json")
    assert "attachment" in resp.headers["content-disposition"]


def test_download_csv():
    resp = client.get(
        "/reviews/download", params={"app_id": "123", "count": 10, "format": "csv"}
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/csv")
    assert resp.text.splitlines()[0].startswith("id,author,rating")


def test_charts_return_png():
    for endpoint in ("/charts/ratings", "/charts/sentiment"):
        resp = client.get(endpoint, params={"app_id": "123", "count": 10})
        assert resp.status_code == 200
        assert resp.headers["content-type"] == "image/png"
        assert resp.content[:8] == b"\x89PNG\r\n\x1a\n"  # PNG magic bytes


def test_app_not_found_maps_to_404(monkeypatch):
    def raise_not_found(*args, **kwargs):
        raise appstore.AppNotFoundError("nope")

    monkeypatch.setattr(appstore, "resolve_app", raise_not_found)
    resp = client.get("/analysis", params={"app_id": "123"})
    assert resp.status_code == 404
