"""PRD F-12, 13장 Adaptive Question Agent: 이력 기반 유사/선수 문제와 복습 계획.

검증(Verification) 실패 문제는 추천에서 제외하고, 승인(approved)된 문제만 재사용한다.
"""
from sqlalchemy.orm import Session

from app.models.models import LearningHistory, Question, Recommendation, Student, StudentAnswer


def build_recommendation(db: Session, student: Student, concept: str | None) -> Recommendation:
    target_history = None
    if concept:
        target_history = (
            db.query(LearningHistory)
            .filter(LearningHistory.student_id == student.id, LearningHistory.concept == concept)
            .first()
        )
    else:
        target_history = (
            db.query(LearningHistory)
            .filter(LearningHistory.student_id == student.id)
            .order_by(LearningHistory.correct_rate.asc())
            .first()
        )

    if target_history is None:
        target_concept = concept or "기초 개념"
        difficulty = "easy"
        reason = "학습 이력이 없어 기초 난이도 문제를 우선 추천합니다."
    else:
        target_concept = target_history.concept
        level = target_history.recommend_level
        difficulty = {"reinforce": "easy", "maintain": "medium", "advance": "hard"}[level]
        reason = (
            f"'{target_concept}' 개념의 최근 정답률은 {target_history.correct_rate * 100:.0f}%이며, "
            f"권장 수준은 '{level}'입니다. {target_history.next_action or ''}"
        )

    answered_ids = {
        row.question_id
        for row in db.query(StudentAnswer.question_id).filter(StudentAnswer.student_id == student.id).all()
    }

    candidates = (
        db.query(Question)
        .filter(
            Question.project_id == student.project_id,
            Question.concept == target_concept,
            Question.approval_status == "approved",
            Question.validation_status == "passed",
        )
        .all()
    )
    fresh = [q for q in candidates if q.id not in answered_ids]
    pool = fresh or candidates

    def difficulty_rank(q: Question) -> int:
        order = {"easy": 0, "medium": 1, "hard": 2}
        target_rank = order.get(difficulty, 1)
        return abs(order.get(q.difficulty, 1) - target_rank)

    pool.sort(key=difficulty_rank)
    selected = pool[:3]

    recommendation = Recommendation(
        student_id=student.id,
        concept=target_concept,
        question_ids=[q.id for q in selected],
        difficulty=difficulty,
        reason=reason,
    )
    db.add(recommendation)
    db.flush()
    return recommendation
