"""PRD F-14, API-18/19: AgentRun 생성/갱신 - 모든 Agent 실행의 재현성과 감사 추적."""
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.models import AgentRun


def start_run(
    db: Session,
    run_type: str,
    project_id: str | None = None,
    model: str = "heuristic",
    retry_of: str | None = None,
    target_id: str | None = None,
) -> AgentRun:
    run = AgentRun(
        project_id=project_id,
        run_type=run_type,
        state="running",
        model=model,
        progress=0,
        current_step="started",
        retry_of=retry_of,
        target_id=target_id,
    )
    db.add(run)
    db.flush()
    return run


def update_run(db: Session, run: AgentRun, progress: int | None = None, current_step: str | None = None) -> AgentRun:
    if progress is not None:
        run.progress = progress
    if current_step is not None:
        run.current_step = current_step
    db.add(run)
    db.flush()
    return run


def finish_run(db: Session, run: AgentRun, success: bool, result: dict | None = None, error: str | None = None) -> AgentRun:
    run.state = "succeeded" if success else "failed"
    run.progress = 100
    run.current_step = "completed"
    run.result = result
    run.error = error
    run.retryable = not success
    run.completed_at = datetime.now(timezone.utc)
    db.add(run)
    db.flush()
    return run
