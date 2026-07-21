"""PRD F-09, API-11, 30장: DOCX 문제집 생성 및 다운로드."""
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.config import EXPORT_DIR
from app.core.database import get_db
from app.core.deps import require_roles
from app.models.models import DocumentExport, Project, Question, User
from app.schemas.schemas import ExportOut, ExportRequest
from app.services.docx_export import build_docx

router = APIRouter(tags=["exports"])


@router.post("/exports/docx", response_model=ExportOut)
def export_docx(
    payload: ExportRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("instructor", "admin")),
):
    project = db.get(Project, payload.project_id)
    if not project:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "프로젝트를 찾을 수 없습니다.")

    questions = db.query(Question).filter(Question.id.in_(payload.question_ids), Question.project_id == payload.project_id).all()
    if not questions:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "내보낼 문제가 없습니다.")

    unapproved = [q for q in questions if q.approval_status != "approved"]
    if unapproved:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            f"승인되지 않은 문제 {len(unapproved)}건이 포함되어 있습니다. 승인된 문제만 내보낼 수 있습니다.",
        )

    export_id_dir = EXPORT_DIR / payload.project_id
    export_id_dir.mkdir(parents=True, exist_ok=True)

    export = DocumentExport(
        project_id=payload.project_id,
        file_name="",
        storage_uri="",
        variant=payload.variant,
        question_ids=payload.question_ids,
        options={"include_citation": payload.include_citation, "shuffle": payload.shuffle},
        status="running",
    )
    db.add(export)
    db.flush()

    file_name = f"{project.lesson_name}_{payload.variant}_{export.id[:8]}.docx"
    file_path = export_id_dir / file_name

    try:
        build_docx(project, questions, payload.variant, payload.include_citation, payload.shuffle, str(file_path))
    except Exception as exc:  # noqa: BLE001
        export.status = "failed"
        db.add(export)
        db.commit()
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, f"DOCX 생성 실패: {exc}") from exc

    export.file_name = file_name
    export.storage_uri = str(file_path)
    export.status = "completed"
    db.add(export)
    db.commit()
    db.refresh(export)

    return ExportOut(
        id=export.id,
        file_name=export.file_name,
        variant=export.variant,
        download_url=f"/api/exports/{export.id}/download",
        created_at=export.created_at,
    )


@router.get("/exports/{export_id}/download")
def download_export(export_id: str, db: Session = Depends(get_db)):
    export = db.get(DocumentExport, export_id)
    if not export or export.status != "completed":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "파일을 찾을 수 없습니다.")
    return FileResponse(
        export.storage_uri,
        filename=export.file_name,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
