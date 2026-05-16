from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.deps import get_current_user, get_visible_project, get_visible_task
from app.models import Task, User
from app.schemas import TaskCreate, TaskRead, TaskUpdate
from app.services.activity import record_activity

router = APIRouter()


@router.post("/projects/{project_id}/tasks", response_model=TaskRead, status_code=status.HTTP_201_CREATED)
def create_task(
    project_id: int,
    payload: TaskCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Task:
    project = get_visible_project(project_id, current_user, db)
    task = Task(project_id=project.id, **payload.model_dump())
    db.add(task)
    db.flush()
    record_activity(db, current_user, "task.create", f"Created task {task.title}", project.id, task.id)
    db.commit()
    db.refresh(task)
    return task


@router.get("/projects/{project_id}/tasks", response_model=list[TaskRead])
def list_tasks(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Task]:
    project = get_visible_project(project_id, current_user, db)
    return list(db.scalars(select(Task).where(Task.project_id == project.id).order_by(Task.updated_at.desc())))


@router.get("/tasks/{task_id}", response_model=TaskRead)
def get_task(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Task:
    return get_visible_task(task_id, current_user, db)


@router.patch("/tasks/{task_id}", response_model=TaskRead)
def update_task(
    task_id: int,
    payload: TaskUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Task:
    task = get_visible_task(task_id, current_user, db)
    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No updates provided")
    for key, value in updates.items():
        setattr(task, key, value)
    record_activity(db, current_user, "task.update", f"Updated task {task.title}", task.project_id, task.id)
    db.commit()
    db.refresh(task)
    return task


@router.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    task = get_visible_task(task_id, current_user, db)
    record_activity(db, current_user, "task.delete", f"Deleted task {task.title}", task.project_id, task.id)
    db.delete(task)
    db.commit()
