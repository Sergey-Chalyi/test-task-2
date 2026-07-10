"""Pydantic models describing the API's request and response payloads."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class Review(BaseModel):
    """A single cleaned App Store review."""

    id: Optional[str] = None
    author: Optional[str] = None
    title: str = ""
    text: str = ""
    rating: int = Field(..., ge=1, le=5)
    version: Optional[str] = None
    updated: Optional[str] = None


class AppInfo(BaseModel):
    """Metadata about the app the reviews belong to."""

    app_id: str
    name: Optional[str] = None
    developer: Optional[str] = None
    average_user_rating: Optional[float] = None
    country: str


class RatingDistribution(BaseModel):
    counts: dict[int, int]
    percentages: dict[int, float]


class Metrics(BaseModel):
    total_reviews: int
    average_rating: float
    median_rating: float
    rating_distribution: RatingDistribution


class SentimentSummary(BaseModel):
    counts: dict[str, int]
    percentages: dict[str, float]
    average_compound_score: float


class KeywordItem(BaseModel):
    keyword: str
    weight: float
    count: int


class Insights(BaseModel):
    sentiment: SentimentSummary
    negative_keywords: list[KeywordItem]
    positive_keywords: list[KeywordItem]
    actionable_insights: list[str]


class AnalysisResponse(BaseModel):
    app: AppInfo
    metrics: Metrics
    insights: Insights
    reviews_analyzed: int


class CollectRequest(BaseModel):
    app_id: Optional[str] = Field(
        default=None, description="Numeric App Store id, e.g. '324684580'."
    )
    app_name: Optional[str] = Field(
        default=None, description="App name to look up when app_id is unknown."
    )
    country: str = Field(default="us", description="Two-letter store country code.")
    count: int = Field(default=100, ge=1, le=500, description="Reviews to collect.")


class CollectResponse(BaseModel):
    app: AppInfo
    count: int
    reviews: list[Review]
