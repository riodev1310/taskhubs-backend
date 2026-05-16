from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.deps import get_current_user, get_visible_project
from app.models import Project, User
from app.schemas import ProjectCreate, ProjectRead, ProjectUpdate
from app.services.activity import record_activity

router = APIRouter()


@router.post("", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Project:
    project = Project(
        name=payload.name,
        description=payload.description,
        status=payload.status,
        owner_id=current_user.id,
    )
    db.add(project)
    db.flush()
    record_activity(db, current_user, "project.create", f"Created project {project.name}", project.id)
    db.commit()
    db.refresh(project)
    return project


@router.get("", response_model=list[ProjectRead])
def list_projects(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Project]:
    query = select(Project).order_by(Project.updated_at.desc())
    if current_user.role != "admin":
        query = query.where(Project.owner_id == current_user.id)
    return list(db.scalars(query))


@router.get("/{project_id}", response_model=ProjectRead)
def get_project(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Project:
    return get_visible_project(project_id, current_user, db)


@router.patch("/{project_id}", response_model=ProjectRead)
def update_project(
    project_id: int,
    payload: ProjectUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Project:
    project = get_visible_project(project_id, current_user, db)
    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No updates provided")
    for key, value in updates.items():
        setattr(project, key, value)
    record_activity(db, current_user, "project.update", f"Updated project {project.name}", project.id)
    db.commit()
    db.refresh(project)
    return project


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    project = get_visible_project(project_id, current_user, db)
    record_activity(db, current_user, "project.delete", f"Deleted project {project.name}", project.id)
    db.delete(project)
    db.commit()
