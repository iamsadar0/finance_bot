from datetime import datetime

from .database import SessionLocal
from .models import Photo, Project, Report, Task, User


def seed_demo_data():
    db = SessionLocal()
    try:
        has_any_data = any(
            db.query(model).first() is not None for model in (User, Project, Task)
        )
        if has_any_data:
            return

        users = [
            User(id=1, name="Анна Менеджер", role="manager"),
            User(id=2, name="Борис Бригадир", role="brigadier"),
            User(id=3, name="Ольга Сотрудник", role="worker"),
            User(id=4, name="Иван Сотрудник", role="worker"),
        ]
        projects = [
            Project(
                id=1,
                name="Уборка офиса",
                address="ул. Ленина, 10",
                status="active",
                brigadier_id=2,
            ),
            Project(
                id=2,
                name="Склад",
                address="ул. Промышленная, 25",
                status="in_progress",
                brigadier_id=2,
            ),
        ]
        tasks = [
            Task(
                id=1,
                project_id=1,
                title="Задача по уборке",
                description="Уборка рабочих кабинетов и переговорной",
                status="in_progress",
                worker_id=3,
            ),
            Task(
                id=2,
                project_id=1,
                title="Мойка полов",
                description="Коридор и зона ресепшн",
                status="active",
                worker_id=4,
            ),
            Task(
                id=3,
                project_id=2,
                title="Уборка стеллажей",
                description="Складская зона А",
                status="completed",
                worker_id=3,
            ),
        ]
        reports = [
            Report(
                id=1,
                project_id=1,
                task_id=1,
                worker_id=3,
                comment="Рабочие кабинеты убраны, переговорная подготовлена к использованию",
                created_at=datetime(2026, 3, 20, 9, 30, 0),
            ),
            Report(
                id=2,
                project_id=2,
                task_id=3,
                worker_id=3,
                comment="Стеллажи очищены, складская зона приведена в порядок",
                created_at=datetime(2026, 3, 21, 18, 15, 0),
            ),
        ]
        photos = [
            Photo(
                id=1,
                task_id=1,
                url="https://example.com/photos/task-1-before.jpg",
                type="before",
            ),
            Photo(
                id=2,
                task_id=1,
                url="https://example.com/photos/task-1-after.jpg",
                type="after",
            ),
            Photo(
                id=3,
                task_id=3,
                url="https://example.com/photos/task-3-before.jpg",
                type="before",
            ),
        ]

        db.add_all(users)
        db.add_all(projects)
        db.add_all(tasks)
        db.add_all(photos)
        db.add_all(reports)
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
