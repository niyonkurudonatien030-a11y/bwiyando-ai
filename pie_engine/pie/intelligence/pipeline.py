"""End-to-end query understanding, routing, retrieval and context pipeline."""
from sqlalchemy.orm import Session
from pie.intelligence.classifier import classify_intent
from pie.intelligence.context import build_context
from pie.intelligence.retrieval import DatabaseBM25Retriever
from pie.intelligence.routing import DomainRouter


class IntelligencePipeline:
    def __init__(self, session: Session, *, verified_only: bool = False):
        self.session = session
        self.router = DomainRouter()
        self.retriever = DatabaseBM25Retriever(session, verified_only=verified_only)

    def prepare(self, query: str, *, language: str | None = None,
                max_results: int = 5, max_context_tokens: int = 2500):
        intent = classify_intent(query, language=language)
        route = self.router.route(intent)
        hits = self.retriever.search(
            query, limit=max_results, language=intent.language,
            department_code=route.department_code
        )
        # If department-specific retrieval has no hits, try all departments.
        if not hits:
            hits = self.retriever.search(query, limit=max_results, language=intent.language)
        context = build_context(hits, max_tokens=max_context_tokens)
        return PipelineResult(intent, route.department_code, hits, context)


class PipelineResult:
    def __init__(self, intent, department_code, hits, context):
        self.intent = intent
        self.department_code = department_code
        self.hits = hits
        self.context = context
