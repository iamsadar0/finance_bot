from fastapi import APIRouter, Body, Depends, HTTPException, Path, Query, status
from sqlalchemy.orm import Session, joinedload

from ..database import get_db
from ..models import Project, Report, Task, User
from ..schemas import ReportCreate, ReportRead, UserRole


router = APIRouter(prefix="/reports", tags=["Отчёты"])

REPORT_BODY_EXAMPLES = {
    "window_cleaning": {
        "summary": "Отчет по уборке офиса",
        "description": "Пример итогового отчета сотрудника по выполненной работе.",
        "value": {
            "project_id": 1,
            "task_id": 1,
            "worker_id": 3,
            "comment": "Рабочие кабинеты убраны, переговорная подготовлена к использованию",
        },
    },
    "dust_removal": {
        "summary": "Отчет по уборке склада",
        "description": "Пример второго отчета для Swagger.",
        "value": {
            "project_id": 2,
            "task_id": 3,
            "worker_id": 3,
            "comment": "Стеллажи очищены, складская зона приведена в порядок",
        },
    },
}


def load_report_with_task(report_id: int, db: Session) -> Report:
    report = (
        db.query(Report)
        .options(joinedload(Report.task))
        .filter(Report.id == report_id)
        .first()
    )
    if report is None:
        raise HTTPException(status_code=404, detail="Отчет не найден")
    return report


@router.post("", include_in_schema=False, response_model=ReportRead, status_code=status.HTTP_201_CREATED)
@router.post(
    "/",
    response_model=ReportRead,
    status_code=status.HTTP_201_CREATED,
    summary="Создать отчет",
    description=(
        "Создает отчет сотрудника по выполненной работе.\n\n"
        "Отчет включает комментарий, дату создания и текущий статус работы."
    ),
)
def create_report(
    payload: ReportCreate = Body(..., openapi_examples=REPORT_BODY_EXAMPLES),
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(Project.id == payload.project_id).first()
    if project is None:
        raise HTTPException(status_code=404, detail="Объект не найден")

    task = db.query(Task).filter(Task.id == payload.task_id).first()
    if task is None:
        raise HTTPException(status_code=404, detail="Работа не найдена")

    if task.project_id != payload.project_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Работа не относится к указанному объекту",
        )

    worker = db.query(User).filter(User.id == payload.worker_id).first()
    if worker is None:
        raise HTTPException(status_code=404, detail="Сотрудник не найден")
    if worker.role != UserRole.worker.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Сотрудник в отчете должен иметь роль 'worker'",
        )

    if task.worker_id is not None and task.worker_id != payload.worker_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Работа назначена другому сотруднику",
        )

    report = Report(
        project_id=payload.project_id,
        task_id=payload.task_id,
        worker_id=payload.worker_id,
        comment=payload.comment,
    )
    db.add(report)
    db.commit()
    db.refresh(report)

    return load_report_with_task(report.id, db)


@router.get("", include_in_schema=False, response_model=list[ReportRead])
@router.get(
    "/",
    response_model=list[ReportRead],
    summary="Получить список отчетов",
    description=(
        "Возвращает все отчеты. Можно дополнительно фильтровать по объекту или сотруднику.\n\n"
        "Примеры запросов:\n"
        "- `GET /reports`\n"
        "- `GET /reports?project_id=1`\n"
        "- `GET /reports?worker_id=3`"
    ),
)
def list_reports(
    project_id: int | None = Query(None, description="Фильтр по объекту", examples=[1]),
    worker_id: int | None = Query(None, description="Фильтр по сотруднику", examples=[3]),
    db: Session = Depends(get_db),
):
    query = db.query(Report).options(joinedload(Report.task))

    if project_id is not None:
        project = db.query(Project).filter(Project.id == project_id).first()
        if project is None:
            raise HTTPException(status_code=404, detail="Объект не найден")
        query = query.filter(Report.project_id == project_id)

    if worker_id is not None:
        worker = db.query(User).filter(User.id == worker_id).first()
        if worker is None:
            raise HTTPException(status_code=404, detail="Сотрудник не найден")
        if worker.role != UserRole.worker.value:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Пользователь не является сотрудником",
            )
        query = query.filter(Report.worker_id == worker_id)

    return query.order_by(Report.created_at.desc(), Report.id.desc()).all()


@router.get(
    "/project/{project_id}",
    response_model=list[ReportRead],
    summary="Получить отчеты по объекту",
    description=(
        "Возвращает все отчеты объекта.\n\n"
        "Пример запроса:\n"
        "- `GET /reports/project/1`"
    ),
)
def get_reports_by_project(
    project_id: int = Path(..., description="ID объекта", examples=[1]),
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if project is None:
        raise HTTPException(status_code=404, detail="Объект не найден")

    return (
        db.query(Report)
        .options(joinedload(Report.task))
        .filter(Report.project_id == project_id)
        .order_by(Report.created_at.desc(), Report.id.desc())
        .all()
    )


@router.get(
    "/worker/{worker_id}",
    response_model=list[ReportRead],
    summary="Получить отчеты по сотруднику",
    description=(
        "Возвращает все отчеты указанного сотрудника.\n\n"
        "Пример запроса:\n"
        "- `GET /reports/worker/3`"
    ),
)
def get_reports_by_worker(
    worker_id: int = Path(..., description="ID сотрудника", examples=[3]),
    db: Session = Depends(get_db),
):
    worker = db.query(User).filter(User.id == worker_id).first()
    if worker is None:
        raise HTTPException(status_code=404, detail="Сотрудник не найден")
    if worker.role != UserRole.worker.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Пользователь не является сотрудником",
        )

    return (
        db.query(Report)
        .options(joinedload(Report.task))
        .filter(Report.worker_id == worker_id)
        .order_by(Report.created_at.desc(), Report.id.desc())
        .all()
    )
