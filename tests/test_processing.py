"""Tests for text cleaning and preprocessing."""

from app.processing import (
    clean_review,
    clean_text,
    combined_text,
    normalize_for_keywords,
)
from app.schemas import Review


def test_clean_text_unescapes_html_and_strips_urls():
    raw = "Great app &amp; fun! Visit https://example.com now"
    cleaned = clean_text(raw)
    # HTML entity is decoded (no literal 'amp;' left) and the URL is removed.
    assert "amp;" not in cleaned
    assert "http" not in cleaned
    assert "example.com" not in cleaned
    assert "Great app" in cleaned and "fun" in cleaned


def test_clean_text_removes_emoji_and_collapses_whitespace():
    raw = "So good 😍😍   really    nice 🎉"
    cleaned = clean_text(raw)
    assert "😍" not in cleaned
    assert "  " not in cleaned  # whitespace collapsed
    assert "good" in cleaned and "nice" in cleaned


def test_clean_text_collapses_repeated_punctuation():
    assert clean_text("Wow!!!!!") == "Wow!"


def test_clean_text_handles_empty():
    assert clean_text("") == ""
    assert clean_text(None) == ""


def test_normalize_for_keywords_lowercases_and_strips_punct():
    assert normalize_for_keywords("Crashes, A LOT!!") == "crashes a lot"


def test_clean_review_cleans_both_fields():
    review = Review(id="1", rating=3, title="Nice &amp; clean", text="Visit https://x.io ok")
    cleaned = clean_review(review)
    assert "amp;" not in cleaned.title
    assert "http" not in cleaned.text
    assert cleaned.rating == 3  # untouched


def test_combined_text_merges_title_and_body():
    review = Review(id="1", rating=5, title="Title", text="Body")
    assert combined_text(review) == "Title. Body"
