"""PRD F-02, API-03/04: 교재 업로드 및 비동기 처리 상태 조회."""
import hashlib
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import STORAGE_DIR, settings
from app.core.database import get_db
from app.core.deps import get_current_user, require_roles
from app.models.models import AgentRun, Material, Project, User
from app.schemas.schemas import JobStatusOut, MaterialOut
from app.services.agent_run import start_run
from app.services.document_worker import process_material_job

router = APIRouter(tags=["materials"])

ALLOWED_EXT = {".pdf", ".docx"}


@router.post("/projects/{project_id}/materials", response_model=JobStatusOut)
async def upload_material(
    project_id: str,
    background_tasks: BackgroundTasks,
    file: UploadFile,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("instructor", "admin")),
):
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "프로젝트를 찾을 수 없습니다.")

    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXT:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "PDF 또는 DOCX 파일만 업로드할 수 있습니다.")

    content = await file.read()
    size_mb = len(content) / (1024 * 1024)
    if size_mb > settings.max_upload_mb:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, f"파일 용량은 {settings.max_upload_mb}MB를 초과할 수 없습니다.")

    project_dir = STORAGE_DIR / project_id
    project_dir.mkdir(parents=True, exist_ok=True)

    material = Material(project_id=project_id, file_name=file.filename or "material", status="uploaded")
    db.add(material)
    db.flush()

    dest_path = project_dir / f"{material.id}{ext}"
    dest_path.write_bytes(content)
    material.storage_uri = str(dest_path)
    material.checksum = hashlib.sha256(content).hexdigest()
    db.add(material)

    run = start_run(db, run_type="document_processing", project_id=project_id, target_id=material.id)
    db.commit()
    db.refresh(run)

    background_tasks.add_task(process_material_job, material.id, run.id)

    return JobStatusOut(
        id=run.id,
        run_type=run.run_type,
        state=run.state,
        progress=run.progress,
        current_step=run.current_step,
        result={"material_id": material.id},
        error=run.error,
        retryable=run.retryable,
        created_at=run.created_at,
        completed_at=run.completed_at,
    )


@router.get("/jobs/{job_id}", response_model=JobStatusOut)
def get_job(job_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    run = db.get(AgentRun, job_id)
    if not run:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "작업을 찾을 수 없습니다.")
    return run


@router.get("/projects/{project_id}/materials", response_model=list[MaterialOut])
def list_materials(project_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return db.query(Material).filter(Material.project_id == project_id).order_by(Material.created_at.desc()).all()
