from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from ..access import (
    ensure_project_access,
    filter_projects_for_user,
    get_user_or_404,
    validate_brigadier_id,
)
from ..database import get_db
from ..models import Project
from ..schemas import ProjectCreate, ProjectRead, ProjectUpdate


router = APIRouter(prefix="/projects", tags=["Объекты"])

PROJECT_BODY_EXAMPLES = {
    "business_center": {
        "summary": "Проект с назначенным бригадиром",
        "description": "Пример создания проекта для demo-данных Swagger.",
        "value": {
            "name": "Уборка офиса",
            "address": "ул. Ленина, 10",
            "status": "active",
            "brigadier_id": 2,
        },
    },
    "residential_complex": {
        "summary": "Второй проект",
        "description": "Еще один пример проекта с другим статусом.",
        "value": {
            "name": "Склад",
            "address": "ул. Промышленная, 25",
            "status": "in_progress",
            "brigadier_id": 2,
        },
    },
}

PROJECT_USER_ID_EXAMPLES = {
    "manager": {
        "summary": "Менеджер видит все проекты",
        "value": 1,
    },
    "brigadier": {
        "summary": "Бригадир видит только свои проекты",
        "value": 2,
    },
}


@router.post("", include_in_schema=False, response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
@router.post(
    "/",
    response_model=ProjectRead,
    status_code=status.HTTP_201_CREATED,
    summary="Создать объект",
    description=(
        "Создает новый объект.\n\n"
        "Пример запроса:\n"
        "- `POST /projects/` с телом из demo-данных Swagger"
    ),
)
def create_project(
    payload: ProjectCreate = Body(..., openapi_examples=PROJECT_BODY_EXAMPLES),
    db: Session = Depends(get_db),
):
    validate_brigadier_id(payload.brigadier_id, db)

    project = Project(
        name=payload.name,
        address=payload.address,
        status=payload.status,
        brigadier_id=payload.brigadier_id,
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


@router.get("", include_in_schema=False, response_model=list[ProjectRead])
@router.get(
    "/",
    response_model=list[ProjectRead],
    summary="Получить список объектов",
    description=(
        "Возвращает список объектов с учетом роли пользователя.\n\n"
        "Примеры запросов:\n"
        "- `GET /projects/?user_id=1` — менеджер видит все объекты\n"
        "- `GET /projects/?user_id=2` — бригадир видит только свои объекты"
    ),
)
def list_projects(
    user_id: int = Query(
        1,
        description="ID пользователя, от имени которого выполняется запрос",
        openapi_examples=PROJECT_USER_ID_EXAMPLES,
    ),
    db: Session = Depends(get_db),
):
    user = get_user_or_404(user_id, db)
    return filter_projects_for_user(db.query(Project), user).all()


@router.get(
    "/{project_id}",
    response_model=ProjectRead,
    summary="Получить объект по ID",
    description=(
        "Возвращает один объект, если у пользователя есть доступ.\n\n"
        "Пример запроса:\n"
        "- `GET /projects/1?user_id=2`"
    ),
)
def get_project(
    project_id: int,
    user_id: int = Query(
        ...,
        description="ID пользователя, от имени которого выполняется запрос",
        openapi_examples=PROJECT_USER_ID_EXAMPLES,
    ),
    db: Session = Depends(get_db),
):
    user = get_user_or_404(user_id, db)
    project = db.query(Project).filter(Project.id == project_id).first()
    if project is None:
        raise HTTPException(status_code=404, detail="Объект не найден")
    ensure_project_access(project, user)
    return project


@router.put(
    "/{project_id}",
    response_model=ProjectRead,
    summary="Обновить объект",
    description=(
        "Обновляет объект по ID.\n\n"
        "Пример запроса:\n"
        "- `PUT /projects/1` с телом из примеров Swagger"
    ),
)
def update_project(
    project_id: int,
    payload: ProjectUpdate = Body(..., openapi_examples=PROJECT_BODY_EXAMPLES),
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if project is None:
        raise HTTPException(status_code=404, detail="Объект не найден")

    validate_brigadier_id(payload.brigadier_id, db)

    project.name = payload.name
    project.address = payload.address
    project.status = payload.status
    project.brigadier_id = payload.brigadier_id
    db.commit()
    db.refresh(project)
    return project


@router.delete(
    "/{project_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удалить объект",
    description="Удаляет объект и связанные с ним работы.",
)
def delete_project(project_id: int, db: Session = Depends(get_db)):
    project = db.query(Project).filter(Project.id == project_id).first()
    if project is None:
        raise HTTPException(status_code=404, detail="Объект не найден")

    db.delete(project)
    db.commit()
