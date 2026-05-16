from sqlalchemy.orm import Session

from app.models import ActivityLog, User


def record_activity(
    db: Session,
    actor: User | None,
    action: str,
    description: str,
    project_id: int | None = None,
    task_id: int | None = None,
    metadata: dict | None = None,
) -> ActivityLog:
    log = ActivityLog(
        actor_id=actor.id if actor else None,
        project_id=project_id,
        task_id=task_id,
        action=action,
        description=description,
        metadata_json=metadata,
    )
    db.add(log)
    return log
