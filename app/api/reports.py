import csv
import io
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.deps import get_current_user, get_visible_project
from app.models import ExportJob, Task, User
from app.schemas import DownloadUrl, ExportJobRead
from app.services import storage
from app.services.activity import record_activity

router = APIRouter()


@router.post("/projects/{project_id}/exports", response_model=ExportJobRead, status_code=status.HTTP_201_CREATED)
def export_project_report(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ExportJob:
    project = get_visible_project(project_id, current_user, db)
    tasks = list(db.scalars(select(Task).where(Task.project_id == project.id).order_by(Task.created_at.asc())))

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["project_id", "project_name", "task_id", "title", "status", "priority", "due_date"])
    for task in tasks:
        writer.writerow([project.id, project.name, task.id, task.title, task.status, task.priority, task.due_date or ""])

    key = storage.build_report_key(project.id, f"project-{project.id}-tasks.csv")
    stored = storage.save_bytes(buffer.getvalue().encode("utf-8"), key, "text/csv", report=True)
    export = ExportJob(
        requested_by=current_user.id,
        project_id=project.id,
        status="completed",
        s3_bucket=stored.bucket,
        s3_key=stored.key,
        completed_at=datetime.now(timezone.utc),
    )
    db.add(export)
    db.flush()
    record_activity(
        db,
        current_user,
        "report.export",
        f"Exported CSV report for {project.name}",
        project.id,
        metadata={"export_id": export.id, "storage_type": stored.storage_type},
    )
    db.commit()
    db.refresh(export)
    return export


@router.get("/exports/{export_id}", response_model=ExportJobRead)
def get_export(
    export_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ExportJob:
    export = db.get(ExportJob, export_id)
    if export is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Export not found")
    get_visible_project(export.project_id, current_user, db)
    return export


@router.get("/exports/{export_id}/download-url", response_model=DownloadUrl)
def get_export_download_url(
    export_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DownloadUrl:
    export = db.get(ExportJob, export_id)
    if export is None or export.s3_key is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Export not found")
    project = get_visible_project(export.project_id, current_user, db)
    record_activity(
        db,
        current_user,
        "report.download_url",
        f"Generated report download URL for {project.name}",
        project.id,
        metadata={"export_id": export.id},
    )
    db.commit()
    return DownloadUrl(
        download_url=storage.presigned_download_url("s3" if export.s3_bucket else "local", export.s3_key, report=True),
        expires_in=900,
    )
