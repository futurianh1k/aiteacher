"""PRD 13장 그림 2: Agent 간 호출 및 LangGraph 상태 흐름.

retrieve_context(RAG Agent) -> generate_batch(Question Generator Agent)
-> verify_batch(Verification Agent) -> (미통과 시 generate_batch 로 최대 1회 재시도)
-> persist. 모든 미통과 문제는 게시(승인)되지 못하고 결과에 issue 로 기록된다.
"""
from typing import TypedDict

from langgraph.graph import END, StateGraph

from app.services import generation
from app.services.verification import verify_draft


class Slot(TypedDict):
    q_type: str
    difficulty: str
    attempts: int


class GenState(TypedDict):
    project_id: str
    topic_query: str | None
    difficulty: str
    slots: list[Slot]
    chunks: list[dict]
    used_chunk_ids: set
    existing_bodies: list[dict]
    results: list[dict]  # {draft, verification}
    issues: list[str]


MAX_ATTEMPTS = 2


def _pick_generator(q_type: str):
    return {
        "multiple_choice": _generate_mc,
        "short_answer": generation.generate_short_answer,
        "practice": generation.generate_practice,
    }[q_type]


def _generate_mc(chunk: dict, difficulty: str) -> dict | None:
    if chunk.get("block_type") == "code":
        return generation.generate_mc_from_code(chunk, difficulty)
    return None  # concept-based MC handled separately (needs distractor pool)


def retrieve_context(state: GenState) -> GenState:
    # RAG Agent(F-03)의 근거 검색은 라우터에서 rag.search_chunks 로 이미 수행되어
    # state["chunks"]로 주입된다. 이 노드는 근거 부족 여부를 기록하는 역할을 한다.
    issues = list(state["issues"])
    if not state["chunks"]:
        issues.append("검색된 근거 Chunk가 없습니다 (근거 부족).")
    return {**state, "issues": issues}


def generate_batch(state: GenState) -> GenState:
    chunks = state["chunks"]
    used = set(state["used_chunk_ids"])
    results = list(state["results"])
    issues = list(state["issues"])
    remaining_slots: list[Slot] = []

    for slot in state["slots"]:
        draft = None
        chosen_chunk = None
        candidates = [c for c in chunks if c["chunk_id"] not in used]
        if slot["q_type"] == "multiple_choice":
            for c in candidates:
                if c.get("block_type") == "code":
                    draft = generation.generate_mc_from_code(c, slot["difficulty"])
                else:
                    draft = generation.generate_mc_from_concept(c, chunks, slot["difficulty"])
                if draft:
                    chosen_chunk = c
                    break
        else:
            gen_fn = _pick_generator(slot["q_type"])
            for c in candidates:
                draft = gen_fn(c, slot["difficulty"])
                if draft:
                    chosen_chunk = c
                    break

        if draft and chosen_chunk:
            used.add(chosen_chunk["chunk_id"])
            results.append({"draft": draft, "verification": None, "attempts": slot["attempts"] + 1})
        else:
            issues.append(f"[{slot['q_type']}] 사용 가능한 근거 Chunk 부족으로 생성하지 못했습니다.")

    return {**state, "used_chunk_ids": used, "results": results, "issues": issues, "slots": remaining_slots}


def verify_batch(state: GenState) -> GenState:
    existing = list(state["existing_bodies"])
    results = []
    retry_slots: list[Slot] = []

    for item in state["results"]:
        if item["verification"] is not None:
            results.append(item)
            continue
        verification = verify_draft(item["draft"], existing)
        item["verification"] = verification
        if verification["passed"]:
            existing.append(item["draft"])
            results.append(item)
        elif item["attempts"] < MAX_ATTEMPTS:
            retry_slots.append(
                Slot(q_type=item["draft"]["type"], difficulty=item["draft"]["difficulty"], attempts=item["attempts"])
            )
        else:
            results.append(item)  # 최종 실패 - 검토 큐로 기록됨

    return {**state, "results": results, "existing_bodies": existing, "slots": retry_slots}


def route_after_verify(state: GenState) -> str:
    return "generate_batch" if state["slots"] else "done"


def build_graph():
    graph = StateGraph(GenState)
    graph.add_node("retrieve_context", retrieve_context)
    graph.add_node("generate_batch", generate_batch)
    graph.add_node("verify_batch", verify_batch)
    graph.set_entry_point("retrieve_context")
    graph.add_edge("retrieve_context", "generate_batch")
    graph.add_edge("generate_batch", "verify_batch")
    graph.add_conditional_edges("verify_batch", route_after_verify, {"generate_batch": "generate_batch", "done": END})
    return graph.compile()


_compiled_graph = None


def get_graph():
    global _compiled_graph
    if _compiled_graph is None:
        _compiled_graph = build_graph()
    return _compiled_graph


def run_generation_pipeline(
    project_id: str,
    chunks: list[dict],
    slots: list[Slot],
    existing_bodies: list[dict],
    topic_query: str | None,
    difficulty: str,
) -> GenState:
    graph = get_graph()
    initial: GenState = {
        "project_id": project_id,
        "topic_query": topic_query,
        "difficulty": difficulty,
        "slots": slots,
        "chunks": chunks,
        "used_chunk_ids": set(),
        "existing_bodies": existing_bodies,
        "results": [],
        "issues": [],
    }
    return graph.invoke(initial)
