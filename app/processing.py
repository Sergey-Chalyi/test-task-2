"""Text cleaning and preprocessing for review analysis.

The goal is to normalise noisy user-generated text (emoji, HTML entities,
URLs, repeated punctuation) so that downstream sentiment and keyword steps
work on clean input, while keeping a human-readable form for display.
"""

from __future__ import annotations

import html
import re
import unicodedata

from .schemas import Review

_URL_RE = re.compile(r"https?://\S+|www\.\S+")
_WHITESPACE_RE = re.compile(r"\s+")
_REPEAT_PUNCT_RE = re.compile(r"([!?.,])\1{2,}")
# Keep letters, numbers and a small set of punctuation used by VADER.
_ALLOWED_RE = re.compile(r"[^0-9a-zA-Z'!?.,:; \n-]")


def clean_text(text: str) -> str:
    """Return a cleaned, human-readable version of ``text``.

    Unescapes HTML, strips URLs, removes control/emoji characters and
    collapses repeated punctuation and whitespace. Casing is preserved so
    the text stays readable and VADER can use capitalisation cues.
    """

    if not text:
        return ""

    text = html.unescape(text)
    text = unicodedata.normalize("NFKC", text)
    text = _URL_RE.sub(" ", text)
    # Drop emoji and other symbols outside the allowed set.
    text = _ALLOWED_RE.sub(" ", text)
    text = _REPEAT_PUNCT_RE.sub(r"\1", text)
    text = _WHITESPACE_RE.sub(" ", text)
    return text.strip()


def normalize_for_keywords(text: str) -> str:
    """Lower-cased, punctuation-light text suited to keyword extraction."""

    text = clean_text(text).lower()
    text = re.sub(r"[^a-z0-9\s-]", " ", text)
    return _WHITESPACE_RE.sub(" ", text).strip()


def clean_review(review: Review) -> Review:
    """Return a copy of ``review`` with cleaned title and text."""

    return review.model_copy(
        update={
            "title": clean_text(review.title),
            "text": clean_text(review.text),
        }
    )


def clean_reviews(reviews: list[Review]) -> list[Review]:
    return [clean_review(r) for r in reviews]


def combined_text(review: Review) -> str:
    """Merge title and body for analysis; the title often carries sentiment."""

    parts = [p for p in (review.title, review.text) if p]
    return ". ".join(parts).strip()
