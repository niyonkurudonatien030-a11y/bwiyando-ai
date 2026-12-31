"""Hybrid retrieval using reciprocal-rank fusion."""
from pie.intelligence.types import RetrievedItem


def reciprocal_rank_fusion(*ranked_lists: list[RetrievedItem], k: int = 60,
                           limit: int = 10) -> list[RetrievedItem]:
    if k <= 0 or not 1 <= limit <= 100:
        raise ValueError("k must be positive and limit must be 1..100")
    fused: dict[str, tuple[float, RetrievedItem]] = {}
    for items in ranked_lists:
        seen = set()
        for rank, item in enumerate(items, start=1):
            if item.chunk_id in seen:
                continue
            seen.add(item.chunk_id)
            prior_score, prior_item = fused.get(item.chunk_id, (0.0, item))
            fused[item.chunk_id] = (prior_score + 1.0 / (k + rank), prior_item)
    ordered = sorted(fused.values(), key=lambda pair: pair[0], reverse=True)[:limit]
    return [
        RetrievedItem(
            document_id=item.document_id, chunk_id=item.chunk_id, title=item.title,
            text=item.text, language=item.language, score=score,
            content_hash=item.content_hash, verification_status=item.verification_status,
            source_title=item.source_title, source_url=item.source_url,
            licence=item.licence, metadata=item.metadata
        )
        for score, item in ordered
    ]
