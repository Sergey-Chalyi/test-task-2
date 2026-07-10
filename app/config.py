"""Application configuration.

Values can be overridden through environment variables, which makes the
service easy to configure when deployed to a cloud platform.
"""

from __future__ import annotations

import os

# --- App Store endpoints -------------------------------------------------

# RSS feed that returns customer reviews as JSON. The feed is paginated,
# returning up to 50 reviews per page and up to 10 pages (~500 reviews).
REVIEWS_RSS_URL = (
    "https://itunes.apple.com/{country}/rss/customerreviews/"
    "page={page}/id={app_id}/sortby={sort}/json"
)

# iTunes Search API, used to resolve a human-readable app name to an id.
SEARCH_URL = "https://itunes.apple.com/search"

# iTunes Lookup API, used to fetch metadata for a known app id.
LOOKUP_URL = "https://itunes.apple.com/lookup"

# --- Defaults ------------------------------------------------------------

DEFAULT_COUNTRY = os.getenv("APPSTORE_COUNTRY", "us")
DEFAULT_REVIEW_COUNT = int(os.getenv("DEFAULT_REVIEW_COUNT", "100"))
MAX_REVIEW_COUNT = int(os.getenv("MAX_REVIEW_COUNT", "500"))
REVIEWS_PER_PAGE = 50
MAX_PAGES = 10  # Apple exposes at most 10 pages of reviews via RSS.

# Network behaviour
HTTP_TIMEOUT = float(os.getenv("HTTP_TIMEOUT", "20"))
HTTP_RETRIES = int(os.getenv("HTTP_RETRIES", "3"))
USER_AGENT = os.getenv("USER_AGENT", "AppStoreReviewAnalyzer/1.0")
