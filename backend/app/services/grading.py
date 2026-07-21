"""PRD F-10, 13장 Grading Agent: "결정론적 채점 우선" 규칙 엔진.

객관식/단답형은 규칙 엔진으로 확정 채점하고, 실습형은 A-07 가정에 따라
자동 확정하지 않고 보조 평가(강사 검토 필요)로 처리한다.
"""
import re

from app.models.models import Question


def _normalize(text: str) -> str:
    return re.sub(r"\s+", "", text.strip().lower())


def grade_answer(question: Question, answer_text: str) -> dict:
    if question.type == "multiple_choice":
        return _grade_multiple_choice(question, answer_text)
    if question.type == "short_answer":
        return _grade_short_answer(question, answer_text)
    return _grade_practice(question, answer_text)


def _grade_multiple_choice(question: Question, answer_text: str) -> dict:
    correct = (question.answer or "").strip()
    is_correct = answer_text.strip() == correct
    return {
        "is_correct": is_correct,
        "score": float(question.points) if is_correct else 0.0,
        "method": "rule",
        "confidence": 1.0,
        "needs_review": False,
        "evidence": f"정답: {correct}",
    }


def _grade_short_answer(question: Question, answer_text: str) -> dict:
    accepted = {_normalize(a) for a in (question.accepted_answers or [question.answer])}
    normalized = _normalize(answer_text)
    is_correct = normalized in accepted and normalized != ""

    if not is_correct:
        try:
            student_num = float(answer_text.strip())
            correct_num = float(question.answer.strip())
            is_correct = abs(student_num - correct_num) < 1e-6
        except (ValueError, AttributeError):
            pass

    needs_review = False
    confidence = 1.0
    if not is_correct and normalized:
        # 근접 표현(오탈자 등)은 확정 오답 처리하되 강사 검토 플래그를 남긴다.
        import difflib

        best_ratio = max((difflib.SequenceMatcher(None, normalized, a).ratio() for a in accepted), default=0.0)
        if best_ratio >= 0.75:
            needs_review = True
            confidence = 0.6

    return {
        "is_correct": is_correct,
        "score": float(question.points) if is_correct else 0.0,
        "method": "rule",
        "confidence": confidence,
        "needs_review": needs_review,
        "evidence": f"허용 답안: {', '.join(question.accepted_answers or [question.answer])}",
    }


def _grade_practice(question: Question, answer_text: str) -> dict:
    return {
        "is_correct": None,
        "score": None,
        "method": "manual_review",
        "confidence": 0.3,
        "needs_review": True,
        "evidence": "실습형 문제는 자동 확정 채점 대상이 아니며 강사의 보조 평가가 필요합니다 (A-07).",
    }
