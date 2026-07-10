"""Serialisation helpers for downloading raw review data."""

from __future__ import annotations

import csv
import io
import json

from .schemas import Review

_CSV_FIELDS = ["id", "author", "rating", "title", "text", "version", "updated"]


def reviews_to_csv(reviews: list[Review]) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=_CSV_FIELDS, extrasaction="ignore")
    writer.writeheader()
    for review in reviews:
        writer.writerow(review.model_dump())
    return buffer.getvalue()


def reviews_to_json(reviews: list[Review]) -> str:
    return json.dumps(
        [review.model_dump() for review in reviews],
        ensure_ascii=False,
        indent=2,
    )
