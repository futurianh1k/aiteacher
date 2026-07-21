"""PRD F-08, 13장 Verification Agent: 근거·난이도·중복·정답·실행 가능성 검증.

핵심 원칙: "미통과 문제 게시 금지" — 여기서 실패한 문제는 approval_status가
approved 로 전이될 수 없고, DOCX 내보내기(F-09) 시 승인 문제만 포함된다.
"""
import difflib

from app.services.code_sandbox import try_execute

DUPLICATE_THRESHOLD = 0.88


def verify_draft(draft: dict, existing_questions: list[dict]) -> dict:
    checks: dict[str, bool] = {}
    issues: list[str] = []

    # 1. 근거(citation) 검사
    has_citation = bool(draft.get("source_chunk") and draft["source_chunk"].get("chunk_id"))
    checks["citation_present"] = has_citation
    if not has_citation:
        issues.append("근거 Chunk가 연결되지 않았습니다.")

    # 2. 정답 개수/일관성 검사
    answer_ok = True
    if draft["type"] == "multiple_choice":
        options = draft.get("options") or []
        answer = draft.get("answer")
        match_count = sum(1 for o in options if o == answer)
        answer_ok = len(options) >= 2 and match_count == 1
        if not answer_ok:
            issues.append("정답이 선택지에 정확히 1개 존재해야 합니다.")
        if len(set(options)) != len(options):
            answer_ok = False
            issues.append("중복된 선택지가 있습니다.")
    elif draft["type"] == "short_answer":
        answer_ok = bool(draft.get("answer")) and bool(draft.get("accepted_answers"))
        if not answer_ok:
            issues.append("허용 답안(accepted_answers)이 없습니다.")
    else:  # practice
        scenario = draft.get("scenario") or {}
        answer_ok = bool(scenario.get("requirements")) and bool(scenario.get("rubric"))
        if not answer_ok:
            issues.append("실습 요구사항 또는 루브릭이 누락되었습니다.")
    checks["answer_valid"] = answer_ok

    # 3. 난이도 검사
    checks["difficulty_valid"] = draft.get("difficulty") in ("easy", "medium", "hard")

    # 4. 중복 검사 (동일 프로젝트 내 기존 문제와 본문 유사도)
    is_duplicate = False
    for existing in existing_questions:
        if existing["type"] != draft["type"]:
            continue
        ratio = difflib.SequenceMatcher(None, existing["body"], draft["body"]).ratio()
        if ratio >= DUPLICATE_THRESHOLD:
            is_duplicate = True
            break
    checks["not_duplicate"] = not is_duplicate
    if is_duplicate:
        issues.append("기존 문제와 유사도가 높아 중복으로 판단되었습니다.")

    # 5. 실행 가능성 검사 (코드가 포함된 경우 재검증)
    runnable_ok = True
    source_chunk = draft.get("source_chunk") or {}
    if source_chunk.get("block_type") == "code" or draft["type"] == "practice":
        code = (draft.get("scenario") or {}).get("starter_code") or ""
        if code and code.strip() != "# 아래에 코드를 작성하세요":
            result = try_execute(code)
            runnable_ok = result.runnable
            if not runnable_ok:
                issues.append(f"코드 실행 검사에 실패했습니다: {result.error}")
    checks["runnable"] = runnable_ok

    passed = all(checks.values())
    score = round(sum(1 for v in checks.values() if v) / len(checks), 3)

    return {"passed": passed, "score": score, "checks": checks, "issues": issues}
