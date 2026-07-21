"""PRD F-11, 13장 Error Analysis Agent: 오답 유형·취약 개념·반복 오류 분석.

원칙: "확인 사실과 AI 추론의 분리" — reason 필드는 채점 결과(정답/제출답안) 비교라는
확인된 사실만 기술하고, 개념 설명 등 추론이 필요한 부분은 Coaching Agent가 담당한다.
"""
import difflib
import re
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.models import ErrorPattern, LearningHistory, Question, Student, StudentAnswer

_NUM_RE = re.compile(r"-?\d+\.?\d*")


def _numbers_close(a: str, b: str) -> bool:
    na = _NUM_RE.findall(a)
    nb = _NUM_RE.findall(b)
    if not na or not nb:
        return False
    try:
        return abs(float(na[0]) - float(nb[0])) <= max(1.0, abs(float(nb[0])) * 0.2)
    except ValueError:
        return False


def classify_error(question: Question, answer_text: str) -> tuple[str, str]:
    """Returns (error_type, reason) based on confirmed facts only."""
    correct = (question.answer or "").strip()
    student = (answer_text or "").strip()

    if not student:
        return "no_attempt", "학생이 답안을 제출하지 않았거나 빈 값을 제출했습니다."

    if question.type == "multiple_choice":
        if _numbers_close(student, correct):
            return "careless_mistake", f"정답 '{correct}'과 수치상 근접한 오답 '{student}'을 선택했습니다 (계산/부호 실수 가능성)."
        ratio = difflib.SequenceMatcher(None, student, correct).ratio()
        if ratio >= 0.5:
            return "concept_confusion", f"정답 '{correct}'과 유사하지만 다른 선택지 '{student}'을 선택했습니다."
        return "concept_misunderstanding", f"정답 '{correct}'과 무관한 선택지 '{student}'을 선택했습니다."

    if question.type == "short_answer":
        ratio = difflib.SequenceMatcher(None, student.lower(), correct.lower()).ratio()
        if ratio >= 0.75:
            return "expression_mismatch", f"제출 답안 '{student}'이 정답 '{correct}'과 표현상 유사하나 허용 규칙과 일치하지 않았습니다."
        if _numbers_close(student, correct):
            return "careless_mistake", f"정답 '{correct}'과 수치상 근접한 답안 '{student}'을 제출했습니다."
        return "concept_misunderstanding", f"제출 답안 '{student}'이 정답 '{correct}'과 근거 없이 상이합니다."

    return "unknown", "실습형 문제는 규칙 기반 오답 유형 분류 대상이 아닙니다."


def record_error_pattern(db: Session, student: Student, question: Question, answer: StudentAnswer) -> ErrorPattern | None:
    if answer.is_correct in (True, None):
        return None

    error_type, reason = classify_error(question, answer.answer)

    existing = (
        db.query(ErrorPattern)
        .filter(
            ErrorPattern.student_id == student.id,
            ErrorPattern.concept == question.concept,
            ErrorPattern.error_type == error_type,
            ErrorPattern.status == "open",
        )
        .first()
    )
    if existing:
        existing.repeat_count += 1
        existing.answer_id = answer.id
        existing.question_id = question.id
        existing.reason = reason
        existing.evidence = f"최근 오답 근거: 문제[{question.id}] 제출답안[{answer.answer}]"
        db.add(existing)
        db.flush()
        return existing

    pattern = ErrorPattern(
        student_id=student.id,
        question_id=question.id,
        answer_id=answer.id,
        concept=question.concept,
        error_type=error_type,
        reason=reason,
        evidence=f"문제[{question.id}] 제출답안[{answer.answer}]",
        confidence=0.75 if error_type != "unknown" else 0.4,
        repeat_count=1,
        status="open",
    )
    db.add(pattern)
    db.flush()
    return pattern


def update_learning_history(db: Session, student: Student, concept: str, is_correct: bool | None) -> LearningHistory:
    history = (
        db.query(LearningHistory)
        .filter(LearningHistory.student_id == student.id, LearningHistory.concept == concept)
        .first()
    )
    if history is None:
        history = LearningHistory(
            student_id=student.id,
            concept=concept,
            attempts=0,
            correct=0,
            correct_rate=0.0,
            review_count=0,
            recommend_level="maintain",
        )

    history.attempts += 1
    if is_correct:
        history.correct += 1
    else:
        history.review_count += 1
    history.correct_rate = round(history.correct / history.attempts, 3) if history.attempts else 0.0
    history.last_studied_at = datetime.now(timezone.utc)

    if history.correct_rate < 0.5:
        history.recommend_level = "reinforce"
        history.next_action = f"'{concept}' 개념 재학습과 기초 난이도 반복 문제가 필요합니다."
    elif history.correct_rate < 0.8:
        history.recommend_level = "maintain"
        history.next_action = f"'{concept}' 개념을 같은 난이도로 1~2회 더 연습하세요."
    else:
        history.recommend_level = "advance"
        history.next_action = f"'{concept}' 개념은 충분히 숙달했습니다. 다음 개념으로 진행하세요."

    db.add(history)
    db.flush()
    return history
