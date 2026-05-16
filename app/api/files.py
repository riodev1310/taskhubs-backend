from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.deps import get_current_user, get_visible_task
from app.models import Project, Task, TaskFile, User
from app.schemas import DownloadUrl, FileLibraryItem, TaskFileRead
from app.services import storage
from app.services.activity import record_activity

router = APIRouter()


@router.get("/files", response_model=list[FileLibraryItem])
def list_visible_files(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[FileLibraryItem]:
    query = (
        select(
            TaskFile,
            Project.id.label("project_id"),
            Project.name.label("project_name"),
            Task.title.label("task_title"),
        )
        .join(Task, TaskFile.task_id == Task.id)
        .join(Project, Task.project_id == Project.id)
        .order_by(TaskFile.created_at.desc())
    )
    if current_user.role != "admin":
        query = query.where(Project.owner_id == current_user.id)

    items: list[FileLibraryItem] = []
    for task_file, project_id, project_name, task_title in db.execute(query):
        payload = TaskFileRead.model_validate(task_file).model_dump()
        items.append(
            FileLibraryItem(
                **payload,
                project_id=project_id,
                project_name=project_name,
                task_title=task_title,
            )
        )
    return items


@router.post("/tasks/{task_id}/files", response_model=TaskFileRead, status_code=status.HTTP_201_CREATED)
def upload_task_file(
    task_id: int,
    file: UploadFile,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TaskFile:
    task = get_visible_task(task_id, current_user, db)
    key = storage.build_task_file_key(task.id, file.filename or "upload.bin")
    stored = storage.save_upload(file, key)
    task_file = TaskFile(
        task_id=task.id,
        uploaded_by=current_user.id,
        original_filename=file.filename or "upload.bin",
        storage_type=stored.storage_type,
        s3_bucket=stored.bucket,
        s3_key=stored.key,
        content_type=stored.content_type,
        file_size=stored.file_size,
    )
    db.add(task_file)
    db.flush()
    record_activity(
        db,
        current_user,
        "file.upload",
        f"Uploaded {task_file.original_filename}",
        task.project_id,
        task.id,
        {"file_id": task_file.id, "storage_type": task_file.storage_type},
    )
    db.commit()
    db.refresh(task_file)
    return task_file


@router.get("/tasks/{task_id}/files", response_model=list[TaskFileRead])
def list_task_files(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[TaskFile]:
    task = get_visible_task(task_id, current_user, db)
    return list(db.scalars(select(TaskFile).where(TaskFile.task_id == task.id).order_by(TaskFile.created_at.desc())))


@router.get("/files/{file_id}/download-url", response_model=DownloadUrl)
def get_file_download_url(
    file_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DownloadUrl:
    task_file = db.get(TaskFile, file_id)
    if task_file is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")
    get_visible_task(task_file.task_id, current_user, db)
    record_activity(
        db,
        current_user,
        "file.download_url",
        f"Generated download URL for {task_file.original_filename}",
        task_file.task.project_id,
        task_file.task_id,
        {"file_id": task_file.id},
    )
    db.commit()
    return DownloadUrl(download_url=storage.presigned_download_url(task_file.storage_type, task_file.s3_key), expires_in=900)


@router.get("/local-files/{file_path:path}", include_in_schema=False)
def download_local_file(file_path: str):
    path = storage.local_path("local", file_path)
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Local file not found")
    return FileResponse(path)


@router.get("/local-reports/{file_path:path}", include_in_schema=False)
def download_local_report(file_path: str):
    path = storage.local_path("local", file_path, report=True)
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Local report not found")
    return FileResponse(path)


@router.delete("/files/{file_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_file(
    file_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    task_file = db.get(TaskFile, file_id)
    if task_file is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")
    task = get_visible_task(task_file.task_id, current_user, db)
    storage.delete_object(task_file.storage_type, task_file.s3_key)
    record_activity(
        db,
        current_user,
        "file.delete",
        f"Deleted {task_file.original_filename}",
        task.project_id,
        task.id,
        {"file_id": task_file.id},
    )
    db.delete(task_file)
    db.commit()
