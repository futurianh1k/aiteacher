"""PRD F-03, API-05: 근거 검색 (Project/Lesson/NCS 필터 + Citation)."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.models import Project, User
from app.schemas.schemas import ChunkHit, RagSearchRequest, RagSearchResponse
from app.services.rag import evidence_is_sufficient, search_chunks

router = APIRouter(prefix="/rag", tags=["rag"])


@router.post("/search", response_model=RagSearchResponse)
def rag_search(payload: RagSearchRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    project = db.get(Project, payload.project_id)
    if not project:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "프로젝트를 찾을 수 없습니다.")

    hits = search_chunks(db, payload.project_id, payload.query, top_k=payload.top_k)
    chunk_hits = [ChunkHit(**h) for h in hits]
    return RagSearchResponse(chunks=chunk_hits, citations=chunk_hits, evidence_sufficient=evidence_is_sufficient(hits))
