from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.deps import require_admin
from app.models import ActivityLog, ExportJob, Project, Task, TaskFile, User
from app.schemas import ActivityLogRead, AdminOverview

router = APIRouter()


@router.get("/overview", response_model=AdminOverview)
def overview(_: User = Depends(require_admin), db: Session = Depends(get_db)) -> AdminOverview:
    recent_activity = list(db.scalars(select(ActivityLog).order_by(ActivityLog.created_at.desc()).limit(12)))
    return AdminOverview(
        users=db.scalar(select(func.count(User.id))) or 0,
        projects=db.scalar(select(func.count(Project.id))) or 0,
        tasks=db.scalar(select(func.count(Task.id))) or 0,
        files=db.scalar(select(func.count(TaskFile.id))) or 0,
        exports=db.scalar(select(func.count(ExportJob.id))) or 0,
        recent_activity=recent_activity,
    )


@router.get("/activity-logs", response_model=list[ActivityLogRead])
def activity_logs(_: User = Depends(require_admin), db: Session = Depends(get_db)) -> list[ActivityLog]:
    return list(db.scalars(select(ActivityLog).order_by(ActivityLog.created_at.desc()).limit(100)))
