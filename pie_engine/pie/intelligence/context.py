"""Build compact, source-traceable context for a downstream language model."""
from pie.intelligence.types import BuiltContext, ContextSource, RetrievedItem


def approximate_tokens(text: str) -> int:
    # Conservative rough estimate only; use the target model tokenizer when available.
    return max(0, (len(text) + 3) // 4)


def build_context(items: list[RetrievedItem], *, max_tokens: int = 2500) -> BuiltContext:
    if max_tokens < 1:
        raise ValueError("max_tokens must be positive")
    blocks = []
    sources = []
    used = 0
    truncated = False
    for item in items:
        header = (f"[Source: {item.title}; verification={item.verification_status}; "
                  f"document_id={item.document_id}; chunk_id={item.chunk_id}]")
        block = f"{header}\n{item.text.strip()}"
        cost = approximate_tokens(block)
        if used + cost > max_tokens:
            remaining_chars = max(0, (max_tokens - used) * 4 - len(header) - 2)
            if remaining_chars > 80:
                block = f"{header}\n{item.text[:remaining_chars].rstrip()} [excerpt truncated]"
                cost = approximate_tokens(block)
                blocks.append(block)
                sources.append(ContextSource(
                    item.document_id, item.chunk_id, item.title, item.content_hash,
                    item.verification_status, item.source_title, item.source_url, item.licence
                ))
                used += cost
            truncated = True
            break
        blocks.append(block)
        sources.append(ContextSource(
            item.document_id, item.chunk_id, item.title, item.content_hash,
            item.verification_status, item.source_title, item.source_url, item.licence
        ))
        used += cost
    return BuiltContext("\n\n---\n\n".join(blocks), tuple(sources), used, truncated)
