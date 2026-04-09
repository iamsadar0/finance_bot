from fastapi import APIRouter, Body, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Photo, Task
from ..schemas import PhotoCreate, PhotoRead


router = APIRouter(prefix="/photos", tags=["Фото"])

PHOTO_BODY_EXAMPLES = {
    "before_photo": {
        "summary": "Фото до выполнения",
        "description": "Заглушка upload для фотографии до начала работ.",
        "value": {
            "task_id": 1,
            "url": "https://example.com/photos/task-1-before.jpg",
            "type": "before",
        },
    },
    "after_photo": {
        "summary": "Фото после выполнения",
        "description": "Заглушка upload для фотографии после завершения работ.",
        "value": {
            "task_id": 1,
            "url": "https://example.com/photos/task-1-after.jpg",
            "type": "after",
        },
    },
}


@router.post(
    "/upload",
    response_model=PhotoRead,
    status_code=status.HTTP_201_CREATED,
    summary="Загрузить фото к задаче",
    description=(
        "Заглушка загрузки: принимает готовый URL фотографии и сохраняет его "
        "как вложение работы."
    ),
)
def upload_photo(
    payload: PhotoCreate = Body(..., openapi_examples=PHOTO_BODY_EXAMPLES),
    db: Session = Depends(get_db),
):
    task = db.query(Task).filter(Task.id == payload.task_id).first()
    if task is None:
        raise HTTPException(status_code=404, detail="Работа не найдена")

    photo = Photo(
        task_id=payload.task_id,
        url=payload.url,
        type=payload.type.value,
    )
    db.add(photo)
    db.commit()
    db.refresh(photo)
    return photo
