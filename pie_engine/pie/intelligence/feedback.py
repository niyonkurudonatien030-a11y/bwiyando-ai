"""Feedback contract; persistence can be wired to Volume 2 knowledge_feedback model."""
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Literal

FeedbackRating = Literal["relevant", "partly_relevant", "irrelevant"]


@dataclass(frozen=True)
class RetrievalFeedback:
    query_fingerprint: str
    chunk_id: str
    rating: FeedbackRating
    comment: str | None
    created_at: datetime


def make_feedback(query_fingerprint: str, chunk_id: str, rating: FeedbackRating,
                  comment: str | None = None) -> RetrievalFeedback:
    if not query_fingerprint or not chunk_id:
        raise ValueError("query_fingerprint and chunk_id are required")
    if rating not in {"relevant", "partly_relevant", "irrelevant"}:
        raise ValueError("invalid feedback rating")
    if comment and len(comment) > 2000:
        raise ValueError("feedback comment exceeds 2000 characters")
    return RetrievalFeedback(query_fingerprint, chunk_id, rating, comment,
                             datetime.now(timezone.utc))
