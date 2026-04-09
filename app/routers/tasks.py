from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from ..access import (
    ensure_task_access,
    filter_tasks_for_user,
    get_user_or_404,
    validate_worker_id,
)
from ..database import get_db
from ..models import Project, Task
from ..schemas import TaskCreate, TaskPatch, TaskRead, TaskUpdate


router = APIRouter(prefix="/tasks", tags=["Работы"])

TASK_BODY_EXAMPLES = {
    "wash_windows": {
        "summary": "Работа для сотрудника",
        "description": "Пример работы, назначенной worker с `user_id=3`.",
        "value": {
            "project_id": 1,
            "title": "Задача по уборке",
            "description": "Уборка рабочих кабинетов и переговорной",
            "status": "in_progress",
            "worker_id": 3,
        },
    },
    "floor_wash": {
        "summary": "Еще одна работа",
        "description": "Пример работы для другого сотрудника.",
        "value": {
            "project_id": 1,
            "title": "Мойка полов",
            "description": "Коридор и зона ресепшн",
            "status": "active",
            "worker_id": 4,
        },
    },
}

TASK_USER_ID_EXAMPLES = {
    "manager": {
        "summary": "Менеджер видит все работы",
        "value": 1,
    },
    "brigadier": {
        "summary": "Бригадир видит работы своих объектов",
        "value": 2,
    },
    "worker": {
        "summary": "Сотрудник видит только свои работы",
        "value": 3,
    },
}


def load_task_with_photos(task_id: int, db: Session) -> Task:
    task = (
        db.query(Task)
        .options(joinedload(Task.photos))
        .filter(Task.id == task_id)
        .first()
    )
    if task is None:
        raise HTTPException(status_code=404, detail="Работа не найдена")
    return task


@router.post("", include_in_schema=False, response_model=TaskRead, status_code=status.HTTP_201_CREATED)
@router.post(
    "/",
    response_model=TaskRead,
    status_code=status.HTTP_201_CREATED,
    summary="Создать работу",
    description=(
        "Создает новую работу внутри объекта.\n\n"
        "Пример запроса:\n"
        "- `POST /tasks/` с телом из demo-данных Swagger"
    ),
)
def create_task(
    payload: TaskCreate = Body(..., openapi_examples=TASK_BODY_EXAMPLES),
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(Project.id == payload.project_id).first()
    if project is None:
        raise HTTPException(status_code=404, detail="Объект не найден")

    validate_worker_id(payload.worker_id, db)

    task = Task(
        project_id=payload.project_id,
        title=payload.title,
        description=payload.description,
        status=payload.status,
        worker_id=payload.worker_id,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return load_task_with_photos(task.id, db)


@router.get("", include_in_schema=False, response_model=list[TaskRead])
@router.get(
    "/",
    response_model=list[TaskRead],
    summary="Получить список работ",
    description=(
        "Возвращает список работ с учетом роли пользователя.\n\n"
        "Примеры запросов:\n"
        "- `GET /tasks/?user_id=1` — менеджер видит все работы\n"
        "- `GET /tasks/?user_id=2` — бригадир видит работы своих объектов\n"
        "- `GET /tasks/?user_id=3` — сотрудник видит только свои работы"
    ),
)
def list_tasks(
    user_id: int = Query(
        1,
        description="ID пользователя, от имени которого выполняется запрос",
        openapi_examples=TASK_USER_ID_EXAMPLES,
    ),
    db: Session = Depends(get_db),
):
    user = get_user_or_404(user_id, db)
    return filter_tasks_for_user(
        db.query(Task).options(joinedload(Task.photos)),
        user,
    ).all()


@router.get(
    "/{task_id}",
    response_model=TaskRead,
    summary="Получить работу по ID",
    description=(
        "Возвращает одну работу, если у пользователя есть доступ.\n\n"
        "Пример запроса:\n"
        "- `GET /tasks/1?user_id=3`"
    ),
)
def get_task(
    task_id: int,
    user_id: int = Query(
        ...,
        description="ID пользователя, от имени которого выполняется запрос",
        openapi_examples=TASK_USER_ID_EXAMPLES,
    ),
    db: Session = Depends(get_db),
):
    user = get_user_or_404(user_id, db)
    task = load_task_with_photos(task_id, db)
    ensure_task_access(task, user)
    return task


@router.put(
    "/{task_id}",
    response_model=TaskRead,
    summary="Обновить работу",
    description=(
        "Обновляет работу по ID.\n\n"
        "Пример запроса:\n"
        "- `PUT /tasks/1` с телом из примеров Swagger"
    ),
)
def update_task(
    task_id: int,
    payload: TaskUpdate = Body(..., openapi_examples=TASK_BODY_EXAMPLES),
    db: Session = Depends(get_db),
):
    task = load_task_with_photos(task_id, db)

    project = db.query(Project).filter(Project.id == payload.project_id).first()
    if project is None:
        raise HTTPException(status_code=404, detail="Объект не найден")

    validate_worker_id(payload.worker_id, db)

    task.project_id = payload.project_id
    task.title = payload.title
    task.description = payload.description
    task.status = payload.status
    task.worker_id = payload.worker_id
    db.commit()
    db.refresh(task)
    return load_task_with_photos(task.id, db)


@router.patch(
    "/{task_id}",
    response_model=TaskRead,
    summary="Частично обновить работу",
    description=(
        "Частично обновляет работу по ID.\n\n"
        "Подходит для мобильного клиента, который меняет только статус или отдельные поля."
    ),
)
def patch_task(
    task_id: int,
    payload: TaskPatch = Body(...),
    db: Session = Depends(get_db),
):
    task = load_task_with_photos(task_id, db)
    update_data = payload.model_dump(exclude_unset=True)

    if "project_id" in update_data:
        project = db.query(Project).filter(Project.id == update_data["project_id"]).first()
        if project is None:
            raise HTTPException(status_code=404, detail="Объект не найден")
        task.project_id = update_data["project_id"]

    if "worker_id" in update_data:
        validate_worker_id(update_data["worker_id"], db)
        task.worker_id = update_data["worker_id"]

    if "title" in update_data:
        task.title = update_data["title"]
    if "description" in update_data:
        task.description = update_data["description"]
    if "status" in update_data:
        task.status = update_data["status"]

    db.commit()
    db.refresh(task)
    return load_task_with_photos(task.id, db)


@router.delete(
    "/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удалить работу",
    description="Удаляет работу по ID.",
)
def delete_task(task_id: int, db: Session = Depends(get_db)):
    task = db.query(Task).filter(Task.id == task_id).first()
    if task is None:
        raise HTTPException(status_code=404, detail="Работа не найдена")

    db.delete(task)
    db.commit()
