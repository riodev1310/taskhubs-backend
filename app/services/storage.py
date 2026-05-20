import os
import posixpath
import shutil
from pathlib import Path
from typing import BinaryIO
from uuid import uuid4

import boto3
from fastapi import UploadFile

from app.core.config import settings


class StoredObject:
    def __init__(
        self,
        storage_type: str,
        key: str,
        bucket: str | None,
        file_size: int,
        content_type: str | None,
    ) -> None:
        self.storage_type = storage_type
        self.key = key
        self.bucket = bucket
        self.file_size = file_size
        self.content_type = content_type


def _clean_name(filename: str) -> str:
    safe = "".join(ch for ch in filename if ch.isalnum() or ch in ("-", "_", ".")).strip(".")
    return safe or "upload.bin"


def _should_use_s3() -> bool:
    return settings.storage_backend.lower() == "s3" and bool(settings.s3_bucket)


def _s3_client():
    return boto3.client("s3", region_name=settings.aws_region)


def build_task_file_key(task_id: int, filename: str) -> str:
    return posixpath.join(settings.s3_upload_prefix, str(task_id), f"{uuid4()}-{_clean_name(filename)}")


def build_report_key(project_id: int, filename: str) -> str:
    return posixpath.join(settings.s3_report_prefix, str(project_id), f"{uuid4()}-{_clean_name(filename)}")


def save_upload(file: UploadFile, key: str) -> StoredObject:
    file.file.seek(0)
    if _should_use_s3():
        size = _stream_size(file.file)
        file.file.seek(0)
        _s3_client().upload_fileobj(
            file.file,
            settings.s3_bucket,
            key,
            ExtraArgs={"ContentType": file.content_type or "application/octet-stream"},
        )
        return StoredObject("s3", key, settings.s3_bucket, size, file.content_type)

    target = Path(settings.upload_dir) / key
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("wb") as output:
        shutil.copyfileobj(file.file, output)
    return StoredObject("local", key, None, target.stat().st_size, file.content_type)


def save_bytes(content: bytes, key: str, content_type: str, report: bool = False) -> StoredObject:
    if _should_use_s3():
        _s3_client().put_object(
            Bucket=settings.s3_bucket,
            Key=key,
            Body=content,
            ContentType=content_type,
        )
        return StoredObject("s3", key, settings.s3_bucket, len(content), content_type)

    base_dir = settings.report_dir if report else settings.upload_dir
    target = Path(base_dir) / key
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    return StoredObject("local", key, None, len(content), content_type)


def presigned_download_url(storage_type: str, key: str, expires_in: int = 900, report: bool = False) -> str:
    if storage_type == "s3" and settings.s3_bucket:
        return _s3_client().generate_presigned_url(
            ClientMethod="get_object",
            Params={"Bucket": settings.s3_bucket, "Key": key},
            ExpiresIn=expires_in,
        )
    local_route = "local-reports" if report else "local-files"
    return f"{settings.backend_public_url.rstrip('/')}/api/{local_route}/{key}"


def local_path(storage_type: str, key: str, report: bool = False) -> Path:
    if storage_type != "local":
        raise FileNotFoundError("Object is not stored locally")
    base_dir = settings.report_dir if report else settings.upload_dir
    path = (Path(base_dir) / key).resolve()
    root = Path(base_dir).resolve()
    if root not in path.parents and path != root:
        raise FileNotFoundError("Invalid object path")
    return path


def delete_object(storage_type: str, key: str, report: bool = False) -> None:
    if storage_type == "s3" and settings.s3_bucket:
        _s3_client().delete_object(Bucket=settings.s3_bucket, Key=key)
        return
    path = local_path(storage_type, key, report=report)
    if path.exists():
        path.unlink()


def ensure_storage_dirs() -> dict[str, bool]:
    results: dict[str, bool] = {}
    for name, directory in {
        "uploads": settings.upload_dir,
        "reports": settings.report_dir,
        "processing": settings.processing_dir,
        "logs": settings.log_dir,
    }.items():
        path = Path(directory)
        path.mkdir(parents=True, exist_ok=True)
        probe = path / ".healthcheck"
        probe.write_text("ok", encoding="utf-8")
        results[name] = probe.exists()
    return results


def _stream_size(stream: BinaryIO) -> int:
    position = stream.tell()
    stream.seek(0, os.SEEK_END)
    size = stream.tell()
    stream.seek(position)
    return size
