"""PRD F-01, API-02: 과정/차시/NCS 기반 작업 단위 생성."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user, require_roles
from app.models.models import Project, User
from app.schemas.schemas import ProjectCreate, ProjectOut

router = APIRouter(prefix="/projects", tags=["projects"])


@router.post("", response_model=ProjectOut)
def create_project(
    payload: ProjectCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("instructor", "admin")),
):
    if not payload.course_name.strip() or not payload.lesson_name.strip():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "course_name과 lesson_name은 필수입니다.")
    duplicate = (
        db.query(Project)
        .filter(
            Project.owner_id == user.id,
            Project.course_name == payload.course_name,
            Project.lesson_name == payload.lesson_name,
        )
        .first()
    )
    if duplicate:
        raise HTTPException(status.HTTP_409_CONFLICT, "동일한 과정/차시 프로젝트가 이미 존재합니다.")

    project = Project(
        course_name=payload.course_name,
        lesson_name=payload.lesson_name,
        ncs_code=payload.ncs_code,
        owner_id=user.id,
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


@router.get("", response_model=list[ProjectOut])
def list_projects(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    query = db.query(Project)
    if user.role == "instructor":
        query = query.filter(Project.owner_id == user.id)
    return query.order_by(Project.created_at.desc()).all()


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(project_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "프로젝트를 찾을 수 없습니다.")
    return project
