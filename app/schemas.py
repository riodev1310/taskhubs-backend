from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class UserCreate(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=8)
    full_name: str = Field(min_length=2, max_length=255)


class UserRead(BaseModel):
    id: int
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserRead


class ProjectCreate(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    description: str | None = None
    status: str = "active"


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=255)
    description: str | None = None
    status: str | None = None


class ProjectRead(BaseModel):
    id: int
    name: str
    description: str | None
    status: str
    owner_id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TaskCreate(BaseModel):
    title: str = Field(min_length=2, max_length=255)
    description: str | None = None
    status: str = "todo"
    priority: str = "medium"
    assignee_id: int | None = None
    due_date: date | None = None


class TaskUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=255)
    description: str | None = None
    status: str | None = None
    priority: str | None = None
    assignee_id: int | None = None
    due_date: date | None = None


class TaskRead(BaseModel):
    id: int
    project_id: int
    title: str
    description: str | None
    status: str
    priority: str
    assignee_id: int | None
    due_date: date | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TaskFileRead(BaseModel):
    id: int
    task_id: int
    uploaded_by: int
    original_filename: str
    storage_type: str
    s3_bucket: str | None
    s3_key: str
    content_type: str | None
    file_size: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class FileLibraryItem(TaskFileRead):
    project_id: int
    project_name: str
    task_title: str


class DownloadUrl(BaseModel):
    download_url: str
    expires_in: int


class ExportJobRead(BaseModel):
    id: int
    requested_by: int
    project_id: int
    status: str
    s3_bucket: str | None
    s3_key: str | None
    created_at: datetime
    completed_at: datetime | None

    model_config = ConfigDict(from_attributes=True)


class ActivityLogRead(BaseModel):
    id: int
    actor_id: int | None
    project_id: int | None
    task_id: int | None
    action: str
    description: str
    metadata_json: dict[str, Any] | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class HealthResponse(BaseModel):
    status: str
    service: str
    detail: dict[str, Any] = {}


class AdminOverview(BaseModel):
    users: int
    projects: int
    tasks: int
    files: int
    exports: int
    recent_activity: list[ActivityLogRead]
