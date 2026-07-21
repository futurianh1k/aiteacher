"""PRD F-04~F-08, F-15, API-06~10: 문제/실습/평가 생성, 검증, 편집/승인."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.agents.pipeline import Slot, run_generation_pipeline
from app.core.config import settings
from app.core.database import get_db
from app.core.deps import get_current_user, require_roles
from app.models.models import (
    Citation,
    EvaluationSet,
    MaterialChunk,
    Project,
    Question,
    QuestionVersion,
    User,
    VerificationResult,
)
from app.schemas.schemas import (
    EvaluationSetGenerateRequest,
    EvaluationSetOut,
    PracticeScenarioGenerateRequest,
    QuestionGenerateRequest,
    QuestionGenerateResponse,
    QuestionOut,
    QuestionPatch,
    VerificationOut,
)
from app.services import generation
from app.services.agent_run import finish_run, start_run
from app.services.rag import search_chunks
from app.services.verification import verify_draft

router = APIRouter(tags=["questions"])


def _project_or_404(db: Session, project_id: str) -> Project:
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "프로젝트를 찾을 수 없습니다.")
    return project


def _candidate_chunks(db: Session, project_id: str, topic_query: str | None) -> list[dict]:
    if topic_query:
        return search_chunks(db, project_id, topic_query, top_k=200)
    chunks = db.query(MaterialChunk).filter(MaterialChunk.project_id == project_id, MaterialChunk.status == "active").all()
    return [
        {
            "chunk_id": c.id,
            "text": c.text,
            "score": 1.0,
            "file_name": c.material.file_name if c.material else "unknown",
            "page": c.page,
            "block_type": c.block_type,
        }
        for c in chunks
    ]


def _persist_generated(db: Session, project_id: str, run_id: str, state: dict, is_eval_only: bool = False) -> list[Question]:
    created: list[Question] = []
    for item in state["results"]:
        draft = item["draft"]
        verification = item["verification"]
        if verification is None:
            continue
        q = Question(
            project_id=project_id,
            type=draft["type"],
            difficulty=draft["difficulty"],
            concept=draft["concept"],
            body=draft["body"],
            options=draft.get("options"),
            answer=draft["answer"],
            accepted_answers=draft.get("accepted_answers"),
            explanation=draft.get("explanation", ""),
            scenario=draft.get("scenario"),
            validation_status="passed" if verification["passed"] else "failed",
            run_id=run_id,
            prompt_version=f"{settings.llm_provider}-v1",
            is_eval_only=is_eval_only,
        )
        db.add(q)
        db.flush()

        source_chunk = draft.get("source_chunk")
        if source_chunk:
            db.add(
                Citation(
                    target_type="question",
                    target_id=q.id,
                    question_id=q.id,
                    chunk_id=source_chunk["chunk_id"],
                    excerpt=source_chunk["text"][:500],
                    score=source_chunk.get("score", 0.0),
                    file_name=source_chunk.get("file_name"),
                    page=source_chunk.get("page"),
                )
            )
        db.add(
            VerificationResult(
                question_id=q.id,
                run_id=run_id,
                passed=verification["passed"],
                score=verification["score"],
                checks=verification["checks"],
                issues=verification["issues"],
            )
        )
        db.flush()
        created.append(q)
    return created


@router.post("/questions/generate", response_model=QuestionGenerateResponse)
def generate_questions(
    payload: QuestionGenerateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("instructor", "admin")),
):
    _project_or_404(db, payload.project_id)
    chunks = _candidate_chunks(db, payload.project_id, payload.topic_query)
    if not chunks:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "근거로 사용할 교재 Chunk가 없습니다. 교재를 먼저 업로드하세요.")

    slots: list[Slot] = []
    for q_type, count in [
        ("multiple_choice", payload.question_types.multiple_choice),
        ("short_answer", payload.question_types.short_answer),
        ("practice", payload.question_types.practice),
    ]:
        slots.extend(Slot(q_type=q_type, difficulty=payload.difficulty, attempts=0) for _ in range(count))
    if not slots:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "생성할 문제 유형과 수를 1개 이상 지정하세요.")

    existing_bodies = [{"type": q.type, "body": q.body} for q in db.query(Question).filter(Question.project_id == payload.project_id).all()]

    run = start_run(db, run_type="question_generation", project_id=payload.project_id, model=settings.llm_provider)
    db.flush()

    state = run_generation_pipeline(payload.project_id, chunks, slots, existing_bodies, payload.topic_query, payload.difficulty)
    created = _persist_generated(db, payload.project_id, run.id, state)

    finish_run(db, run, success=True, result={"created": len(created), "requested": len(slots), "issues": state["issues"]})
    db.commit()
    for q in created:
        db.refresh(q)
    return QuestionGenerateResponse(run_id=run.id, questions=[QuestionOut.model_validate(q) for q in created])


@router.post("/practice-scenarios/generate", response_model=QuestionGenerateResponse)
def generate_practice_scenario(
    payload: PracticeScenarioGenerateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("instructor", "admin")),
):
    _project_or_404(db, payload.project_id)
    chunks = search_chunks(db, payload.project_id, f"{payload.scope} {payload.goal}", top_k=50) or _candidate_chunks(
        db, payload.project_id, None
    )
    if not chunks:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "근거로 사용할 교재 Chunk가 없습니다.")

    existing_bodies = [{"type": q.type, "body": q.body} for q in db.query(Question).filter(Question.project_id == payload.project_id).all()]
    run = start_run(db, run_type="practice_generation", project_id=payload.project_id, model=settings.llm_provider)
    db.flush()

    slots = [Slot(q_type="practice", difficulty=payload.difficulty, attempts=0)]
    state = run_generation_pipeline(payload.project_id, chunks, slots, existing_bodies, payload.scope, payload.difficulty)
    if not state["results"]:
        finish_run(db, run, success=False, error="실행 불가로 판단되어 실습 시나리오를 생성하지 못했습니다.")
        db.commit()
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "실습 시나리오를 생성하지 못했습니다 (실행 가능성 검증 실패).")

    created = _persist_generated(db, payload.project_id, run.id, state)
    finish_run(db, run, success=True, result={"created": len(created)})
    db.commit()
    for q in created:
        db.refresh(q)
    return QuestionGenerateResponse(run_id=run.id, questions=[QuestionOut.model_validate(q) for q in created])


@router.post("/evaluation-sets/generate", response_model=EvaluationSetOut)
def generate_evaluation_set(
    payload: EvaluationSetGenerateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("instructor", "admin")),
):
    _project_or_404(db, payload.project_id)
    chunks = _candidate_chunks(db, payload.project_id, None)
    if not chunks:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "근거로 사용할 교재 Chunk가 없습니다.")

    slots: list[Slot] = []
    for q_type, count in [
        ("multiple_choice", payload.ratios.multiple_choice),
        ("short_answer", payload.ratios.short_answer),
        ("practice", payload.ratios.practice),
    ]:
        slots.extend(Slot(q_type=q_type, difficulty="medium", attempts=0) for _ in range(count))
    if not slots:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "평가 문항 유형별 수량을 지정하세요.")

    existing_bodies = [{"type": q.type, "body": q.body} for q in db.query(Question).filter(Question.project_id == payload.project_id).all()]
    run = start_run(db, run_type="evaluation_generation", project_id=payload.project_id, model=settings.llm_provider)
    db.flush()

    state = run_generation_pipeline(payload.project_id, chunks, slots, existing_bodies, payload.purpose, "medium")
    created = _persist_generated(db, payload.project_id, run.id, state, is_eval_only=True)

    per_question_points = payload.total_points // max(len(created), 1)
    for q in created:
        q.points = per_question_points
        db.add(q)

    eval_set = EvaluationSet(
        project_id=payload.project_id,
        purpose=payload.purpose,
        question_ids=[q.id for q in created],
        total_points=per_question_points * len(created),
        distribution=payload.difficulty_distribution,
    )
    db.add(eval_set)
    finish_run(db, run, success=True, result={"created": len(created)})
    db.commit()
    db.refresh(eval_set)
    return eval_set


@router.get("/projects/{project_id}/questions", response_model=list[QuestionOut])
def list_questions(project_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _project_or_404(db, project_id)
    query = db.query(Question).filter(Question.project_id == project_id, Question.is_eval_only == False)  # noqa: E712
    if user.role == "student":
        query = query.filter(Question.approval_status == "approved")
    return query.order_by(Question.created_at.desc()).all()


@router.post("/questions/{question_id}/verify", response_model=VerificationOut)
def verify_question(question_id: str, db: Session = Depends(get_db), user: User = Depends(require_roles("instructor", "admin"))):
    question = db.get(Question, question_id)
    if not question:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "문제를 찾을 수 없습니다.")

    citation = question.citations[0] if question.citations else None
    draft = {
        "type": question.type,
        "body": question.body,
        "answer": question.answer,
        "options": question.options,
        "accepted_answers": question.accepted_answers,
        "difficulty": question.difficulty,
        "scenario": question.scenario,
        "source_chunk": {"chunk_id": citation.chunk_id, "block_type": None} if citation else None,
    }
    existing_bodies = [
        {"type": q.type, "body": q.body}
        for q in db.query(Question).filter(Question.project_id == question.project_id, Question.id != question.id).all()
    ]
    result = verify_draft(draft, existing_bodies)

    question.validation_status = "passed" if result["passed"] else "failed"
    db.add(question)
    vr = VerificationResult(question_id=question.id, passed=result["passed"], score=result["score"], checks=result["checks"], issues=result["issues"])
    db.add(vr)
    db.commit()
    db.refresh(vr)
    return vr


@router.patch("/questions/{question_id}", response_model=QuestionOut)
def patch_question(
    question_id: str,
    payload: QuestionPatch,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("instructor", "admin")),
):
    question = db.get(Question, question_id)
    if not question:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "문제를 찾을 수 없습니다.")

    snapshot = {
        "body": question.body,
        "answer": question.answer,
        "options": question.options,
        "accepted_answers": question.accepted_answers,
        "explanation": question.explanation,
        "difficulty": question.difficulty,
        "approval_status": question.approval_status,
    }
    db.add(
        QuestionVersion(
            question_id=question.id,
            version_no=question.version_no,
            snapshot=snapshot,
            edited_by=user.id,
            approval_status=question.approval_status,
        )
    )

    content_changed = False
    for field in ("body", "answer", "options", "accepted_answers", "explanation", "difficulty"):
        value = getattr(payload, field)
        if value is not None:
            setattr(question, field, value)
            content_changed = True

    if content_changed:
        question.version_no += 1
        question.validation_status = "draft"  # 편집 후 재검증 필요
        question.approval_status = "pending"

    if payload.approval == "approved":
        if question.validation_status != "passed":
            raise HTTPException(status.HTTP_409_CONFLICT, "검증을 통과한 문제만 승인할 수 있습니다.")
        question.approval_status = "approved"
        question.approved_by = user.id
        from datetime import datetime, timezone

        question.approved_at = datetime.now(timezone.utc)
    elif payload.approval == "pending":
        question.approval_status = "pending"

    db.add(question)
    db.commit()
    db.refresh(question)
    return question
