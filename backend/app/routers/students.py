"""PRD F-10~F-12, API-12~17: 학생 풀이/채점/오답분석/코칭/적응형 추천."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user, require_roles
from app.models.models import Citation, ErrorPattern, Feedback, LearningHistory, Project, Question, Student, StudentAnswer, User
from app.schemas.schemas import (
    AnswerResultOut,
    AnswerSubmitRequest,
    CitationOut,
    ErrorPatternOut,
    FeedbackOut,
    HistoryItemOut,
    QuestionOut,
    RecommendationOut,
    RecommendationRequest,
    StudentEnrollRequest,
    StudentOut,
)
from app.services.adaptive import build_recommendation
from app.services.coaching import generate_coaching
from app.services.error_analysis import record_error_pattern, update_learning_history
from app.services.grading import grade_answer

router = APIRouter(tags=["students"])


def _get_or_create_student(db: Session, user: User, project_id: str) -> Student:
    student = db.query(Student).filter(Student.user_id == user.id, Student.project_id == project_id).first()
    if student:
        return student
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "프로젝트를 찾을 수 없습니다.")
    student = Student(user_id=user.id, project_id=project_id, display_name=user.display_name)
    db.add(student)
    db.flush()
    return student


@router.post("/students/enroll", response_model=StudentOut)
def enroll(payload: StudentEnrollRequest, db: Session = Depends(get_db), user: User = Depends(require_roles("student"))):
    student = _get_or_create_student(db, user, payload.project_id)
    db.commit()
    db.refresh(student)
    return student


@router.post("/answers", response_model=AnswerResultOut)
def submit_answer(payload: AnswerSubmitRequest, db: Session = Depends(get_db), user: User = Depends(require_roles("student"))):
    question = db.get(Question, payload.question_id)
    if not question:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "문제를 찾을 수 없습니다.")
    if question.approval_status != "approved":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "승인되지 않은 문제는 풀 수 없습니다.")

    student = _get_or_create_student(db, user, question.project_id)

    attempt_no = (
        db.query(StudentAnswer)
        .filter(StudentAnswer.student_id == student.id, StudentAnswer.question_id == question.id)
        .count()
        + 1
    )

    grading = grade_answer(question, payload.answer)
    answer = StudentAnswer(
        student_id=student.id,
        question_id=question.id,
        answer=payload.answer,
        is_correct=grading["is_correct"],
        score=grading["score"],
        attempt_no=attempt_no,
        response_time=payload.response_time,
        method=grading["method"],
        confidence=grading["confidence"],
        needs_review=grading["needs_review"],
        grading_evidence=grading["evidence"],
    )
    db.add(answer)
    db.flush()

    if grading["is_correct"] is not None:
        update_learning_history(db, student, question.concept, grading["is_correct"])
        if grading["is_correct"] is False:
            record_error_pattern(db, student, question, answer)

    db.commit()
    db.refresh(answer)
    return answer


@router.post("/answers/{answer_id}/grade", response_model=AnswerResultOut)
def regrade_answer(answer_id: str, db: Session = Depends(get_db), user: User = Depends(require_roles("instructor", "admin"))):
    answer = db.get(StudentAnswer, answer_id)
    if not answer:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "답안을 찾을 수 없습니다.")
    question = db.get(Question, answer.question_id)
    grading = grade_answer(question, answer.answer)
    answer.is_correct = grading["is_correct"]
    answer.score = grading["score"]
    answer.method = grading["method"]
    answer.confidence = grading["confidence"]
    answer.needs_review = grading["needs_review"]
    answer.grading_evidence = grading["evidence"]
    db.add(answer)
    db.commit()
    db.refresh(answer)
    return answer


@router.post("/answers/{answer_id}/error-analysis", response_model=ErrorPatternOut)
def error_analysis(answer_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    answer = db.get(StudentAnswer, answer_id)
    if not answer:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "답안을 찾을 수 없습니다.")
    if answer.is_correct is not False:
        raise HTTPException(status.HTTP_409_CONFLICT, "오답인 답안만 분석할 수 있습니다.")
    student = db.get(Student, answer.student_id)
    question = db.get(Question, answer.question_id)
    pattern = record_error_pattern(db, student, question, answer)
    db.commit()
    db.refresh(pattern)
    return pattern


@router.get("/students/me/history", response_model=list[HistoryItemOut])
def my_history(
    project_id: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("student")),
):
    student_ids = [s.id for s in db.query(Student).filter(Student.user_id == user.id).all()]
    if project_id:
        target = db.query(Student).filter(Student.user_id == user.id, Student.project_id == project_id).first()
        student_ids = [target.id] if target else []
    if not student_ids:
        return []
    return (
        db.query(LearningHistory)
        .filter(LearningHistory.student_id.in_(student_ids))
        .order_by(LearningHistory.correct_rate.asc())
        .all()
    )


@router.post("/feedback/{answer_id}/coaching", response_model=FeedbackOut)
def coaching(answer_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    answer = db.get(StudentAnswer, answer_id)
    if not answer:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "답안을 찾을 수 없습니다.")
    student = db.get(Student, answer.student_id)
    if user.role == "student" and student.user_id != user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "본인의 답안만 조회할 수 있습니다.")
    question = db.get(Question, answer.question_id)
    error_pattern = (
        db.query(ErrorPattern)
        .filter(ErrorPattern.answer_id == answer.id)
        .order_by(ErrorPattern.created_at.desc())
        .first()
    )
    feedback = generate_coaching(db, student, question, answer, error_pattern)
    db.commit()
    db.refresh(feedback)

    citations = db.query(Citation).filter(Citation.target_type == "feedback", Citation.target_id == feedback.id).all()
    return FeedbackOut(
        id=feedback.id,
        why_wrong=feedback.why_wrong,
        concept_explanation=feedback.concept_explanation,
        review_steps=feedback.review_steps,
        grounded=feedback.grounded,
        citations=[CitationOut.model_validate(c) for c in citations],
        created_at=feedback.created_at,
    )


@router.post("/recommendations/adaptive", response_model=RecommendationOut)
def adaptive_recommendation(
    payload: RecommendationRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("student", "instructor", "admin")),
):
    if user.role == "student":
        student = _get_or_create_student(db, user, payload.project_id)
    else:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "강사/관리자는 학생 계정으로 추천을 조회해야 합니다.")

    rec = build_recommendation(db, student, payload.concept)
    db.commit()
    db.refresh(rec)

    questions = db.query(Question).filter(Question.id.in_(rec.question_ids)).all() if rec.question_ids else []
    return RecommendationOut(
        id=rec.id,
        concept=rec.concept,
        difficulty=rec.difficulty,
        reason=rec.reason,
        questions=[QuestionOut.model_validate(q) for q in questions],
        created_at=rec.created_at,
    )
