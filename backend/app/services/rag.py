"""PRD F-03, 13장 RAG Agent: project/lesson/NCS 필터 + Retriever + (경량) Reranker."""
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.models import MaterialChunk
from app.services.embeddings import cosine_similarity, embed_text


def search_chunks(db: Session, project_id: str, query: str, top_k: int = 5) -> list[dict]:
    chunks = (
        db.query(MaterialChunk)
        .filter(MaterialChunk.project_id == project_id, MaterialChunk.status == "active")
        .all()
    )
    if not chunks:
        return []

    query_vec = embed_text(query)
    scored = []
    for chunk in chunks:
        if not chunk.embedding:
            continue
        score = cosine_similarity(query_vec, chunk.embedding)
        # 코드 블록/제목 매칭 등 키워드 중첩 보정 (경량 rerank)
        keyword_boost = _keyword_overlap(query, chunk.text)
        combined = 0.7 * score + 0.3 * keyword_boost
        scored.append((combined, chunk))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    top = scored[:top_k]

    results = []
    for score, chunk in top:
        material = chunk.material
        results.append(
            {
                "chunk_id": chunk.id,
                "text": chunk.text,
                "score": round(float(score), 4),
                "file_name": material.file_name if material else "unknown",
                "page": chunk.page,
                "block_type": chunk.block_type,
            }
        )
    return results


def evidence_is_sufficient(hits: list[dict]) -> bool:
    if not hits:
        return False
    return hits[0]["score"] >= settings.rag_evidence_threshold


def _keyword_overlap(query: str, text: str) -> float:
    q_tokens = {t.lower() for t in query.split() if len(t) > 1}
    if not q_tokens:
        return 0.0
    t_tokens = {t.lower() for t in text.split()}
    overlap = len(q_tokens & t_tokens)
    return overlap / len(q_tokens)
