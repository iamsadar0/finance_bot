from fastapi import HTTPException, status
from sqlalchemy.orm import Query, Session

from .models import Project, Task, User
from .schemas import UserRole


def get_user_or_404(user_id: int, db: Session, detail: str = "Пользователь не найден") -> User:
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=404, detail=detail)
    return user


def validate_brigadier_id(brigadier_id: int | None, db: Session) -> None:
    if brigadier_id is None:
        return

    brigadier = get_user_or_404(brigadier_id, db, detail="Бригадир не найден")
    if brigadier.role != UserRole.brigadier.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Назначенный бригадир должен иметь роль 'brigadier'",
        )


def validate_worker_id(worker_id: int | None, db: Session) -> None:
    if worker_id is None:
        return

    worker = get_user_or_404(worker_id, db, detail="Сотрудник не найден")
    if worker.role != UserRole.worker.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Назначенный сотрудник должен иметь роль 'worker'",
        )


def filter_projects_for_user(query: Query, user: User) -> Query:
    if user.role == UserRole.manager.value:
        return query
    if user.role == UserRole.brigadier.value:
        return query.filter(Project.brigadier_id == user.id)

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Сотрудник может просматривать только свои задачи",
    )


def ensure_project_access(project: Project, user: User) -> None:
    if user.role == UserRole.manager.value:
        return
    if user.role == UserRole.brigadier.value and project.brigadier_id == user.id:
        return

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Объект недоступен этому пользователю",
    )


def filter_tasks_for_user(query: Query, user: User) -> Query:
    if user.role == UserRole.manager.value:
        return query
    if user.role == UserRole.brigadier.value:
        return query.join(Project).filter(Project.brigadier_id == user.id)
    return query.filter(Task.worker_id == user.id)


def ensure_task_access(task: Task, user: User) -> None:
    if user.role == UserRole.manager.value:
        return
    if user.role == UserRole.brigadier.value and task.project.brigadier_id == user.id:
        return
    if user.role == UserRole.worker.value and task.worker_id == user.id:
        return

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Работа недоступна этому пользователю",
    )
