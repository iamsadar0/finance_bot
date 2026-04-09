from datetime import datetime
import json
from pathlib import Path

from .database import SessionLocal, init_db
from .models import Photo, Project, Report, Task, User


def load_legacy_snapshot(snapshot_path: str | Path) -> dict[str, list[dict]]:
    path = Path(snapshot_path)
    if not path.exists():
        raise FileNotFoundError(f"Snapshot file not found: {path}")

    with path.open("r", encoding="utf-8") as file:
        data = json.load(file)

    if not isinstance(data, dict):
        raise ValueError("Legacy snapshot must be a JSON object")

    return {
        "users": data.get("users", []),
        "projects": data.get("projects", []),
        "tasks": data.get("tasks", []),
        "photos": data.get("photos", []),
        "reports": data.get("reports", []),
    }


def migrate_legacy_snapshot(snapshot_path: str | Path) -> dict[str, int]:
    snapshot = load_legacy_snapshot(snapshot_path)
    init_db()

    db = SessionLocal()
    try:
        users_count = _migrate_users(db, snapshot["users"])
        projects_count = _migrate_projects(db, snapshot["projects"])
        tasks_count = _migrate_tasks(db, snapshot["tasks"])
        photos_count = _migrate_photos(db, snapshot["photos"])
        reports_count = _migrate_reports(db, snapshot["reports"])
        db.commit()
        return {
            "users": users_count,
            "projects": projects_count,
            "tasks": tasks_count,
            "photos": photos_count,
            "reports": reports_count,
        }
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def _migrate_users(db, users: list[dict]) -> int:
    for item in users:
        db.merge(
            User(
                id=item.get("id"),
                name=item["name"],
                role=item["role"],
            )
        )
    db.flush()
    return len(users)


def _migrate_projects(db, projects: list[dict]) -> int:
    for item in projects:
        db.merge(
            Project(
                id=item.get("id"),
                name=item["name"],
                address=item["address"],
                status=item.get("status", "active"),
                brigadier_id=item.get("brigadier_id"),
            )
        )
    db.flush()
    return len(projects)


def _migrate_tasks(db, tasks: list[dict]) -> int:
    for item in tasks:
        db.merge(
            Task(
                id=item.get("id"),
                project_id=item["project_id"],
                title=item["title"],
                description=item.get("description"),
                status=item.get("status", "active"),
                worker_id=item.get("worker_id"),
            )
        )
    db.flush()
    return len(tasks)


def _migrate_photos(db, photos: list[dict]) -> int:
    for item in photos:
        db.merge(
            Photo(
                id=item.get("id"),
                task_id=item["task_id"],
                url=item["url"],
                type=item["type"],
            )
        )
    db.flush()
    return len(photos)


def _migrate_reports(db, reports: list[dict]) -> int:
    for item in reports:
        created_at = item.get("created_at")
        if isinstance(created_at, str):
            created_at = datetime.fromisoformat(created_at)

        db.merge(
            Report(
                id=item.get("id"),
                project_id=item["project_id"],
                task_id=item["task_id"],
                worker_id=item["worker_id"],
                comment=item["comment"],
                created_at=created_at,
            )
        )
    db.flush()
    return len(reports)
