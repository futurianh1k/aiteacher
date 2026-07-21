"""PRD F-11(코칭)/13장 Coaching Agent: 학생 수준별 교재 근거 설명 생성.

핵심 통제: "근거 없는 설명 차단" — RAG 검색으로 충분한 근거를 찾지 못하면
grounded=False 로 표시하고 근거 없는 설명을 생성하지 않는다.
"""
from sqlalchemy.orm import Session

from app.models.models import Citation, ErrorPattern, Feedback, Question, Student, StudentAnswer
from app.services.rag import evidence_is_sufficient, search_chunks


def generate_coaching(
    db: Session,
    student: Student,
    question: Question,
    answer: StudentAnswer,
    error_pattern: ErrorPattern | None,
) -> Feedback:
    hits = search_chunks(db, question.project_id, question.concept, top_k=2)
    grounded = evidence_is_sufficient(hits)

    why_wrong = (
        f"제출한 답안 '{answer.answer}'은(는) 정답 '{question.answer}'과 일치하지 않습니다."
        if answer.is_correct is False
        else "정답입니다."
    )
    if error_pattern:
        why_wrong += f" 확인된 오답 유형: {error_pattern.error_type} ({error_pattern.reason})"

    if grounded:
        top = hits[0]
        concept_explanation = (
            f"교재 근거({top['file_name']}"
            + (f", {top['page']}페이지" if top.get("page") else "")
            + f"): {top['text'][:400]}"
        )
        review_steps = [
            f"교재 '{top['file_name']}'에서 '{question.concept}' 관련 설명을 다시 확인하세요.",
            "동일 개념의 유사 문제를 다시 풀어보세요.",
            "직접 코드를 실행해 결과를 눈으로 확인하세요.",
        ]
    else:
        concept_explanation = "관련 교재 근거를 충분히 확보하지 못해 세부 설명을 제공할 수 없습니다. 강사 검토가 필요합니다."
        review_steps = ["강사에게 해당 문제에 대한 추가 설명을 요청하세요."]

    feedback = Feedback(
        answer_id=answer.id,
        student_id=student.id,
        error_pattern_id=error_pattern.id if error_pattern else None,
        why_wrong=why_wrong,
        concept_explanation=concept_explanation,
        review_steps=review_steps,
        grounded=grounded,
    )
    db.add(feedback)
    db.flush()

    if grounded:
        for hit in hits:
            db.add(
                Citation(
                    target_type="feedback",
                    target_id=feedback.id,
                    chunk_id=hit["chunk_id"],
                    excerpt=hit["text"][:500],
                    score=hit["score"],
                    file_name=hit["file_name"],
                    page=hit.get("page"),
                )
            )
        db.flush()

    return feedback
