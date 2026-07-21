"""PRD 13장 Question Generator Agent.

기본 구현(LLM_PROVIDER=heuristic)은 외부 LLM 없이도 항상 동작해야 하므로,
Qwen3-32B 대신 결정론적 규칙 기반 생성기를 사용한다. 핵심 원칙(6.Executive Summary)인
"교재 근거 100%"를 지키기 위해 문제 본문/정답은 반드시 교재 Chunk에서 발췌하거나
(코드의 경우) 실제로 실행한 결과를 사용한다. OPENAI_API_KEY 설정 시 llm_provider.py의
자유생성 경로로 대체할 수 있다.
"""
import random
import re

from app.services.code_sandbox import try_execute

_HEADING_RE = re.compile(r"^\[(.*?)\]\s*\n?")
_SENT_SPLIT_RE = re.compile(r"(?<=[.?!다\.])\s+")


def _extract_concept(text: str, fallback: str) -> str:
    m = _HEADING_RE.match(text)
    if m and m.group(1).strip():
        return m.group(1).strip()
    first_line = text.strip().split("\n")[0]
    return (first_line[:40] or fallback).strip()


def _strip_heading(text: str) -> str:
    return _HEADING_RE.sub("", text).strip()


def _first_sentence(text: str, max_len: int = 160) -> str:
    body = _strip_heading(text)
    parts = [p.strip() for p in _SENT_SPLIT_RE.split(body) if p.strip()]
    if not parts:
        return body[:max_len]
    sentence = parts[0]
    return sentence[:max_len]


def _mutate_output(correct: str) -> list[str]:
    variants: set[str] = set()
    numbers = re.findall(r"-?\d+\.?\d*", correct)
    if numbers:
        for n in numbers[:1]:
            try:
                if "." in n:
                    val = float(n)
                    for delta in (1, -1):
                        variants.add(correct.replace(n, str(round(val + delta, 2)), 1))
                else:
                    val = int(n)
                    for delta in (1, -1, 2):
                        variants.add(correct.replace(n, str(val + delta), 1))
            except ValueError:
                pass
    lines = correct.split("\n")
    if len(lines) > 1:
        variants.add("\n".join(reversed(lines)))
    if correct.strip():
        variants.add("(출력 없음)")
        variants.add(correct.upper() if correct != correct.upper() else correct.lower())
    variants.discard(correct)
    return list(variants)


def generate_mc_from_code(chunk: dict, difficulty: str) -> dict | None:
    code = _strip_heading(chunk["text"])
    if chunk.get("block_type") != "code":
        return None
    result = try_execute(code)
    if not result.runnable or not result.stdout:
        return None
    correct = result.stdout
    distractors = _mutate_output(correct)
    if len(distractors) < 2:
        return None
    options = distractors[:3] + [correct]
    random.shuffle(options)
    concept = _extract_concept(chunk["text"], "코드 실행 결과")
    return {
        "type": "multiple_choice",
        "concept": concept,
        "body": f"다음 Python 코드를 실행했을 때 출력되는 결과로 옳은 것은?\n\n```python\n{code}\n```",
        "options": options,
        "answer": correct,
        "accepted_answers": None,
        "explanation": f"코드를 실제로 실행하면 다음과 같이 출력됩니다:\n{correct}",
        "scenario": None,
        "source_chunk": chunk,
        "difficulty": difficulty,
    }


def generate_mc_from_concept(chunk: dict, distractor_pool: list[dict], difficulty: str) -> dict | None:
    if chunk.get("block_type") == "code":
        return None
    correct_sentence = _first_sentence(chunk["text"])
    if len(correct_sentence) < 8:
        return None
    concept = _extract_concept(chunk["text"], "핵심 개념")
    candidates = [c for c in distractor_pool if c["chunk_id"] != chunk["chunk_id"] and c.get("block_type") != "code"]
    wrong_sentences = []
    for c in candidates:
        s = _first_sentence(c["text"])
        if s and s != correct_sentence and len(s) > 8:
            wrong_sentences.append(s)
    if len(wrong_sentences) < 3:
        return None
    random.shuffle(wrong_sentences)
    options = wrong_sentences[:3] + [correct_sentence]
    random.shuffle(options)
    return {
        "type": "multiple_choice",
        "concept": concept,
        "body": f"다음 중 '{concept}'에 대한 설명으로 가장 적절한 것은?",
        "options": options,
        "answer": correct_sentence,
        "accepted_answers": None,
        "explanation": f"교재 근거: {correct_sentence}",
        "scenario": None,
        "source_chunk": chunk,
        "difficulty": difficulty,
    }


def generate_short_answer(chunk: dict, difficulty: str) -> dict | None:
    if chunk.get("block_type") == "code":
        code = _strip_heading(chunk["text"])
        result = try_execute(code)
        if not result.runnable or not result.stdout:
            return None
        concept = _extract_concept(chunk["text"], "코드 실행 결과")
        answer = result.stdout.strip()
        accepted = list({answer, answer.strip(), answer.replace(" ", "")})
        return {
            "type": "short_answer",
            "concept": concept,
            "body": f"다음 Python 코드를 실행했을 때의 출력 결과를 작성하시오.\n\n```python\n{code}\n```",
            "options": None,
            "answer": answer,
            "accepted_answers": accepted,
            "explanation": f"코드 실행 결과: {answer}",
            "scenario": None,
            "source_chunk": chunk,
            "difficulty": difficulty,
        }

    concept = _extract_concept(chunk["text"], "")
    if not concept or len(concept) > 40:
        return None
    sentence = _first_sentence(chunk["text"])
    if len(sentence) < 8:
        return None
    body = f"다음 설명에 해당하는 개념의 이름을 작성하시오.\n\n\"{sentence}\""
    accepted = list({concept, concept.lower(), concept.replace(" ", "")})
    return {
        "type": "short_answer",
        "concept": concept,
        "body": body,
        "options": None,
        "answer": concept,
        "accepted_answers": accepted,
        "explanation": f"교재 근거 문단에서 정의한 개념명은 '{concept}'입니다.",
        "scenario": None,
        "source_chunk": chunk,
        "difficulty": difficulty,
    }


def generate_practice(chunk: dict, difficulty: str) -> dict | None:
    code = None
    concept_text = chunk["text"]
    if chunk.get("block_type") == "code":
        code = _strip_heading(chunk["text"])
    concept = _extract_concept(chunk["text"], "실습 과제")
    background = _first_sentence(concept_text, 200) or f"{concept} 관련 실습입니다."

    if code:
        goal = f"주어진 예시 코드를 참고하여 '{concept}' 개념을 활용하는 프로그램을 작성한다."
        starter = code
    else:
        goal = f"'{concept}' 개념을 활용하는 간단한 Python 프로그램을 작성한다."
        starter = "# 아래에 코드를 작성하세요\n"

    scenario = {
        "background": background,
        "goal": goal,
        "starter_code": starter,
        "requirements": [
            f"'{concept}' 개념을 코드에 명시적으로 활용할 것",
            "표준 입출력을 사용하여 결과를 print로 출력할 것",
            "실행 시 오류가 발생하지 않을 것",
        ],
        "procedure": [
            "요구사항을 분석하고 필요한 변수를 정의한다",
            f"'{concept}' 관련 로직을 작성한다",
            "실행 결과를 확인하고 예외 상황을 점검한다",
        ],
        "deliverables": ["실행 가능한 .py 파일", "실행 결과 스크린샷 또는 출력 로그"],
        "rubric": [
            {"criterion": "요구사항 충족", "points": 40},
            {"criterion": "정상 실행 여부", "points": 30},
            {"criterion": "코드 가독성", "points": 30},
        ],
        "environment": "Python 3.11",
    }
    return {
        "type": "practice",
        "concept": concept,
        "body": f"[실습] {concept}\n\n배경: {background}\n목표: {goal}",
        "options": None,
        "answer": "채점 기준(rubric) 참고 - 자동 정답 없음, 보조 평가 대상",
        "accepted_answers": None,
        "explanation": "실습형 문제는 자동 확정이 아닌 보조 평가를 기본으로 합니다 (A-07).",
        "scenario": scenario,
        "source_chunk": chunk,
        "difficulty": difficulty,
    }
