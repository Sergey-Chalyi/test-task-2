# Apple Store Review Analysis API

A REST API that collects user reviews from the **Apple App Store** for any app,
processes and cleans the text, and returns **rating metrics** and **NLP-driven
insights** — sentiment analysis, common complaint keywords, and prioritised,
actionable recommendations. Raw review data can be downloaded as JSON or CSV,
and rating/sentiment distributions can be rendered as PNG charts.

Built with **FastAPI**. Sentiment uses **VADER**; keyword extraction uses
**TF-IDF** (scikit-learn); charts use **matplotlib**.

🎥 **[Watch the video demo](https://drive.google.com/file/d/1IY4K2McmpIaRzG1CHGi_gz3-zCrHF91T/view?usp=sharing)** (Google Drive).

---

## Table of contents

- [Features](#features)
- [Project structure](#project-structure)
- [Quick start](#quick-start)
- [API reference](#api-reference)
- [Approach & design decisions](#approach--design-decisions)
- [Sample report](#sample-report)
- [Testing](#testing)
- [Deployment](#deployment)
- [Limitations & future work](#limitations--future-work)
- [Video demo](#video-demo)

---

## Features

- **Data collection** — fetches up to 100 (configurable, max 500) reviews for a
  specified app via Apple's public customer-reviews RSS feed. Apps can be
  referenced by numeric App Store id **or** by name (resolved via the iTunes
  Search API). Robust error handling for invalid ids, unknown apps, apps with
  no reviews, and transient network failures (with retries).
- **Data processing** — extracts `rating`, `title`, `text`, author and version;
  cleans HTML entities, URLs, emoji and repeated punctuation.
- **Metrics** — average & median rating, and the full 1–5★ distribution with
  counts and percentages.
- **Insights (NLP)** — VADER sentiment (positive / neutral / negative),
  TF-IDF keyword/phrase extraction from negative and positive reviews, and
  rule-based **actionable insights** mapped to product problem areas
  (stability, performance, login, monetisation, UX, support, features).
- **Downloads** — raw reviews as JSON or CSV.
- **Visualisation** *(bonus)* — rating and sentiment charts as PNG endpoints.
- **Deployment** *(bonus)* — Dockerfile + `Procfile` for Cloud Run / Heroku /
  Render.
- **Interactive docs** — Swagger UI at `/docs`, ReDoc at `/redoc`.

## Project structure

```
app/
  main.py           FastAPI app and endpoints
  config.py         Endpoints, defaults, env-var overrides
  schemas.py        Pydantic request/response models
  appstore.py       Review collection + app lookup (with error handling)
  processing.py     Text cleaning / preprocessing
  metrics.py        Rating statistics
  insights.py       Sentiment, keyword extraction, actionable insights
  visualization.py  matplotlib charts (PNG)
  export.py         JSON / CSV serialisation
  analysis.py       Pipeline orchestration + in-memory cache
scripts/
  generate_report.py  Builds the Markdown sample report + charts
tests/                pytest suite (offline, deterministic)
reports/              Generated sample report and chart images
```

## Quick start

**Requirements:** Python 3.10+.

```bash
# 1. Clone and enter the project
cd test-task-2

# 2. Create a virtual environment and install dependencies
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 3. Run the API
python run.py                      # or: uvicorn app.main:app --reload
```

The API is now on <http://localhost:8000>. Open <http://localhost:8000/docs>
for interactive Swagger documentation.

### Try it

```bash
# Analyse by app id (Spotify) — metrics + insights
curl "http://localhost:8000/analysis?app_id=324684580&count=100"

# Analyse by name (the app is looked up automatically)
curl "http://localhost:8000/analysis?app_name=Instagram&count=100"

# Collect raw reviews
curl -X POST http://localhost:8000/reviews/collect \
     -H "Content-Type: application/json" \
     -d '{"app_name": "Spotify", "count": 100, "country": "us"}'

# Download raw reviews as CSV
curl -L "http://localhost:8000/reviews/download?app_id=324684580&format=csv" -o reviews.csv

# Save the rating-distribution chart
curl "http://localhost:8000/charts/ratings?app_id=324684580" -o ratings.png
```

## API reference

| Method | Path                 | Description |
| ------ | -------------------- | ----------- |
| GET    | `/health`            | Liveness probe. |
| GET    | `/`                  | Service metadata + endpoint list. |
| GET    | `/apps/search`       | Resolve an app **name** → App Store id + metadata. |
| POST   | `/reviews/collect`   | Collect & clean raw reviews for a specified app. |
| GET    | `/reviews/download`  | Download raw reviews as `json` or `csv`. |
| GET    | `/analysis`          | Full **metrics + insights** for an app. |
| GET    | `/charts/ratings`    | PNG bar chart of the rating distribution. |
| GET    | `/charts/sentiment`  | PNG pie chart of the sentiment distribution. |

**Common query / body parameters**

- `app_id` *(string)* — numeric App Store id (e.g. `324684580`), **or**
- `app_name` *(string)* — app name to look up (id takes precedence if both given).
- `country` *(string, default `us`)* — two-letter App Store storefront.
- `count` *(int, default `100`, max `500`)* — number of reviews to collect.

**Error handling** — unknown app or no reviews → `404`; missing identifier →
`422`; upstream App Store failure → `502`.

### Example `/analysis` response (abridged)

```json
{
  "app": { "app_id": "324684580", "name": "Spotify: Music and Podcasts", "country": "us" },
  "metrics": {
    "total_reviews": 100,
    "average_rating": 4.05,
    "median_rating": 5.0,
    "rating_distribution": {
      "counts": { "1": 18, "2": 2, "3": 3, "4": 11, "5": 66 },
      "percentages": { "1": 18.0, "2": 2.0, "3": 3.0, "4": 11.0, "5": 66.0 }
    }
  },
  "insights": {
    "sentiment": { "counts": { "positive": 75, "neutral": 9, "negative": 16 } },
    "negative_keywords": [ { "keyword": "ads", "count": 6, "weight": 0.93 } ],
    "actionable_insights": [
      "Ads & monetisation: raised in 6 negative review(s) (37.5% of negatives). Reassess monetisation ..."
    ]
  },
  "reviews_analyzed": 100
}
```

## Approach & design decisions

**Data source.** Apple's public customer-reviews RSS feed
(`itunes.apple.com/{country}/rss/customerreviews/...`) returns reviews as JSON,
paginated 50 per page up to ~500 total. It needs no API key or scraping, which
makes the service simple and reliable. App names are resolved to ids through the
iTunes Search API, so callers don't need to know the numeric id. The RSS feed's
occasional leading "app metadata" entry (which lacks a rating) is detected and
skipped, and reviews are de-duplicated by id across pages.

**Layered architecture.** Each concern is a small, independently testable
module — collection, processing, metrics, insights, visualisation — wired
together by `analysis.py`. The API layer (`main.py`) is thin: it validates
input, calls the pipeline, and maps domain errors to HTTP status codes.

**Sentiment: VADER.** VADER is a lexicon + rule-based model designed for short,
informal text (it understands emphasis, negation and punctuation). It needs no
training data or model download, keeping the service lightweight and fast — a
good fit for app reviews. Title and body are combined before scoring because the
title often carries the strongest sentiment.

**Keywords: TF-IDF.** Negative (and positive) reviews are vectorised with
TF-IDF over unigrams **and** bigrams, and terms are ranked by summed weight.
TF-IDF surfaces terms that are *distinctive* to the negative set rather than
merely frequent, and bigrams capture phrases like "battery drain" or "log in".
A curated stop-word list removes generic filler ("app", "iphone", …).

**Actionable insights.** Rather than dumping keywords, the service maps the
language of negative reviews onto a taxonomy of common product problem areas
(stability, performance, login/accounts, ads/monetisation, usability, support,
missing features) and reports which themes dominate, with counts and share of
negatives — turning raw text into prioritised recommendations.

**Caching.** A collection pass is cached in-memory (15 min TTL) per
`(app_id, country, count)` so the metrics, insights, download and chart
endpoints can share one fetch instead of re-hitting Apple each time.

## Sample report

A full generated report for **Spotify** — metrics, sentiment, keyword tables,
actionable insights, illustrative reviews and embedded charts — is in
[`reports/sample_report.md`](reports/sample_report.md).

Regenerate it (or build one for any app) with:

```bash
python -m scripts.generate_report --app-name "Spotify" --count 100
# or
python -m scripts.generate_report --app-id 324684580 --country us --count 100
```

## Testing

```bash
pytest
```

36 tests cover text cleaning, metrics, sentiment/keyword extraction, the
App Store parsing/pagination logic, and every API endpoint. Network calls are
stubbed, so the suite is fully **offline and deterministic**.

## Deployment

The app reads `$PORT`, so it runs as-is on most platforms.

**Docker**

```bash
docker build -t review-api .
docker run -p 8000:8000 review-api
```

**Google Cloud Run**

```bash
gcloud run deploy review-api --source . --port 8000 --allow-unauthenticated
```

**Heroku / Render** — the included `Procfile` starts uvicorn bound to `$PORT`.

## Limitations & future work

- Apple's RSS feed exposes at most ~500 reviews per app; "100 random reviews"
  is sampled from the most-recent feed.
- VADER is English-tuned; non-English storefronts would benefit from a
  multilingual model.
- The in-memory cache is per-process; a shared cache (Redis) would be needed
  behind multiple workers.
- Aspect-based sentiment and topic modelling (e.g. BERTopic) would deepen the
  insight section.

---

## Video demo

A short screen recording of the API in action — collecting reviews, returning
metrics & insights, rendering charts, downloading raw data and handling errors:

▶️ **https://drive.google.com/file/d/1IY4K2McmpIaRzG1CHGi_gz3-zCrHF91T/view?usp=sharing**
