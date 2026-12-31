"""Database-backed BM25 and optional semantic retrieval contracts."""
from typing import Protocol
from sqlalchemy import select
from sqlalchemy.orm import Session
from pie.db.models import DocumentationSource, KnowledgeChunk, KnowledgeDocument
from pie.intelligence.bm25 import BM25Index
from pie.intelligence.types import RetrievedItem


class SemanticRetriever(Protocol):
    def search(self, query: str, *, limit: int = 10, language: str | None = None) -> list[RetrievedItem]:
        ...


class DatabaseBM25Retriever:
    def __init__(self, session: Session, *, verified_only: bool = False, max_corpus: int = 20000):
        self.session = session
        self.verified_only = verified_only
        self.max_corpus = max_corpus

    def search(self, query: str, *, limit: int = 10, language: str | None = None,
               department_code: str | None = None) -> list[RetrievedItem]:
        if not query.strip():
            return []
        if not 1 <= limit <= 100:
            raise ValueError("limit must be between 1 and 100")
        stmt = select(KnowledgeChunk, KnowledgeDocument, DocumentationSource).join(
            KnowledgeDocument, KnowledgeChunk.document_id == KnowledgeDocument.id
        ).outerjoin(
            DocumentationSource, KnowledgeDocument.source_id == DocumentationSource.id
        )
        if language:
            stmt = stmt.where(KnowledgeDocument.language == language)
        if department_code:
            from pie.db.models import KnowledgeDomain
            stmt = stmt.join(KnowledgeDomain, KnowledgeDocument.domain_id == KnowledgeDomain.id)
            stmt = stmt.where(KnowledgeDomain.code == department_code)
        if self.verified_only:
            stmt = stmt.where(KnowledgeDocument.verification_status == "verified")
        rows = self.session.execute(stmt.limit(self.max_corpus)).all()
        documents = {str(chunk.id): chunk.text for chunk, _, _ in rows}
        index = BM25Index(documents)
        ranked = index.search(query, limit=limit)
        lookup = {str(chunk.id): (chunk, doc, source) for chunk, doc, source in rows}
        results = []
        for rank in ranked:
            chunk, doc, source = lookup[rank.key]
            results.append(RetrievedItem(
                document_id=str(doc.id), chunk_id=str(chunk.id), title=doc.title,
                text=chunk.text, language=doc.language, score=rank.score,
                content_hash=doc.content_hash,
                verification_status=doc.verification_status,
                source_title=source.title if source else None,
                source_url=source.source_url if source else None,
                licence=doc.licence or (source.licence if source else None),
                metadata=chunk.metadata_json or {},
            ))
        return results
