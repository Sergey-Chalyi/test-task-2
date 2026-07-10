"""FastAPI application exposing the review-analysis pipeline over REST.

Endpoints
---------
GET  /health                      Liveness probe.
GET  /apps/search                 Resolve an app name -> App Store metadata.
POST /reviews/collect             Collect raw reviews for an app.
GET  /reviews/download            Download raw reviews as JSON or CSV.
GET  /analysis                    Full metrics + insights for an app.
GET  /charts/ratings              PNG rating-distribution chart.
GET  /charts/sentiment            PNG sentiment-distribution chart.

Interactive documentation is served at /docs (Swagger) and /redoc.
"""

from __future__ import annotations

import logging
from typing import Optional

from fastapi import FastAPI, HTTPException, Query, Response

from . import __version__, analysis, appstore, export, visualization
from .schemas import AppInfo, CollectRequest, CollectResponse

logging.basicConfig(level=logging.INFO)

app = FastAPI(
    title="Apple Store Review Analysis API",
    version=__version__,
    description=(
        "Collect Apple App Store reviews for any app and get ratings metrics, "
        "sentiment analysis, negative-review keywords and actionable insights."
    ),
)


def _handle_appstore_errors(func_name: str, exc: Exception) -> HTTPException:
    """Map collection errors onto appropriate HTTP status codes."""

    if isinstance(exc, appstore.AppNotFoundError):
        return HTTPException(status_code=404, detail=str(exc))
    if isinstance(exc, appstore.NoReviewsError):
        return HTTPException(status_code=404, detail=str(exc))
    if isinstance(exc, appstore.AppStoreError):
        return HTTPException(status_code=502, detail=f"Upstream error: {exc}")
    logging.exception("Unexpected error in %s", func_name)
    return HTTPException(status_code=500, detail="Internal server error.")


@app.get("/health", tags=["meta"])
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.get("/", tags=["meta"])
def root() -> dict:
    return {
        "name": "Apple Store Review Analysis API",
        "version": __version__,
        "docs": "/docs",
        "endpoints": [
            "/apps/search",
            "/reviews/collect",
            "/reviews/download",
            "/analysis",
            "/charts/ratings",
            "/charts/sentiment",
        ],
    }


@app.get("/apps/search", response_model=AppInfo, tags=["apps"])
def search_app(
    name: str = Query(..., description="App name to look up."),
    country: str = Query("us", description="Two-letter store country code."),
) -> AppInfo:
    """Resolve a human-readable app name to its App Store id and metadata."""

    try:
        return appstore.search_app(name, country=country)
    except Exception as exc:  # noqa: BLE001 - mapped to HTTP below
        raise _handle_appstore_errors("search_app", exc) from exc


@app.post("/reviews/collect", response_model=CollectResponse, tags=["reviews"])
def collect_reviews(request: CollectRequest) -> CollectResponse:
    """Collect and clean raw reviews for a specified app."""

    if not request.app_id and not request.app_name:
        raise HTTPException(
            status_code=422, detail="Provide either 'app_id' or 'app_name'."
        )
    try:
        result = analysis.analyze(
            app_id=request.app_id,
            app_name=request.app_name,
            country=request.country,
            count=request.count,
        )
    except Exception as exc:  # noqa: BLE001
        raise _handle_appstore_errors("collect_reviews", exc) from exc

    return CollectResponse(
        app=result.app,
        count=len(result.reviews),
        reviews=result.reviews,
    )


def _run_analysis(
    app_id: Optional[str], app_name: Optional[str], country: str, count: int
):
    if not app_id and not app_name:
        raise HTTPException(
            status_code=422, detail="Provide either 'app_id' or 'app_name'."
        )
    try:
        return analysis.analyze(
            app_id=app_id, app_name=app_name, country=country, count=count
        )
    except Exception as exc:  # noqa: BLE001
        raise _handle_appstore_errors("analysis", exc) from exc


@app.get("/analysis", tags=["analysis"])
def get_analysis(
    app_id: Optional[str] = Query(None, description="Numeric App Store id."),
    app_name: Optional[str] = Query(None, description="App name (if id unknown)."),
    country: str = Query("us"),
    count: int = Query(100, ge=1, le=500),
):
    """Return ratings metrics and NLP insights for an app."""

    result = _run_analysis(app_id, app_name, country, count)
    return result.response


@app.get("/reviews/download", tags=["reviews"])
def download_reviews(
    app_id: Optional[str] = Query(None),
    app_name: Optional[str] = Query(None),
    country: str = Query("us"),
    count: int = Query(100, ge=1, le=500),
    format: str = Query("json", pattern="^(json|csv)$"),
):
    """Download the raw collected reviews as a JSON or CSV file."""

    result = _run_analysis(app_id, app_name, country, count)
    slug = result.app.app_id
    if format == "csv":
        content = export.reviews_to_csv(result.reviews)
        media_type = "text/csv"
        filename = f"reviews_{slug}.csv"
    else:
        content = export.reviews_to_json(result.reviews)
        media_type = "application/json"
        filename = f"reviews_{slug}.json"

    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/charts/ratings", tags=["charts"])
def chart_ratings(
    app_id: Optional[str] = Query(None),
    app_name: Optional[str] = Query(None),
    country: str = Query("us"),
    count: int = Query(100, ge=1, le=500),
):
    """PNG bar chart of the rating distribution."""

    result = _run_analysis(app_id, app_name, country, count)
    png = visualization.rating_distribution_chart(
        result.response.metrics,
        title=f"Rating distribution — {result.app.name or result.app.app_id}",
    )
    return Response(content=png, media_type="image/png")


@app.get("/charts/sentiment", tags=["charts"])
def chart_sentiment(
    app_id: Optional[str] = Query(None),
    app_name: Optional[str] = Query(None),
    country: str = Query("us"),
    count: int = Query(100, ge=1, le=500),
):
    """PNG pie chart of the sentiment distribution."""

    result = _run_analysis(app_id, app_name, country, count)
    png = visualization.sentiment_distribution_chart(
        result.response.insights.sentiment,
        title=f"Sentiment — {result.app.name or result.app.app_id}",
    )
    return Response(content=png, media_type="image/png")
