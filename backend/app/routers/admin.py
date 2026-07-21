"""PRD API-18/19, 33장: 관리자 운영 - AgentRun 조회 및 실패 작업 재시도 (UC-07)."""
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_roles
from app.models.models import AgentRun, Material, User
from app.schemas.schemas import AgentRunOut, JobStatusOut, RetryRequest
from app.services.agent_run import start_run
from app.services.document_worker import process_material_job

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/agent-runs", response_model=list[AgentRunOut])
def list_agent_runs(
    project_id: str | None = None,
    run_type: str | None = None,
    state: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin")),
):
    query = db.query(AgentRun)
    if project_id:
        query = query.filter(AgentRun.project_id == project_id)
    if run_type:
        query = query.filter(AgentRun.run_type == run_type)
    if state:
        query = query.filter(AgentRun.state == state)
    return query.order_by(AgentRun.created_at.desc()).limit(200).all()


@router.post("/jobs/{job_id}/retry", response_model=JobStatusOut)
def retry_job(
    job_id: str,
    payload: RetryRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin")),
):
    old_run = db.get(AgentRun, job_id)
    if not old_run:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "작업을 찾을 수 없습니다.")
    if old_run.state != "failed":
        raise HTTPException(status.HTTP_409_CONFLICT, "실패한 작업만 재시도할 수 있습니다.")
    if old_run.run_type != "document_processing" or not old_run.target_id:
        raise HTTPException(status.HTTP_409_CONFLICT, "이 작업 유형은 재시도를 지원하지 않습니다 (document_processing만 지원).")

    material = db.get(Material, old_run.target_id)
    if not material:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "대상 자료를 찾을 수 없습니다.")

    new_run = start_run(
        db,
        run_type="document_processing",
        project_id=old_run.project_id,
        target_id=material.id,
        retry_of=old_run.id,
    )
    db.commit()
    db.refresh(new_run)

    background_tasks.add_task(process_material_job, material.id, new_run.id)

    return JobStatusOut(
        id=new_run.id,
        run_type=new_run.run_type,
        state=new_run.state,
        progress=new_run.progress,
        current_step=new_run.current_step,
        result={"material_id": material.id, "retry_of": old_run.id, "reason": payload.reason},
        error=new_run.error,
        retryable=new_run.retryable,
        created_at=new_run.created_at,
        completed_at=new_run.completed_at,
    )
