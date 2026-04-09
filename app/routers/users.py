from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Project, Task, User
from ..schemas import UserRole
from ..schemas import UserCreate, UserRead, UserUpdate


router = APIRouter(prefix="/users", tags=["Пользователи"])


@router.post("/", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_user(payload: UserCreate, db: Session = Depends(get_db)):
    user = User(name=payload.name, role=payload.role.value)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.get("/", response_model=list[UserRead])
def list_users(db: Session = Depends(get_db)):
    return db.query(User).all()


@router.get("/{user_id}", response_model=UserRead)
def get_user(user_id: int, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    return user


@router.put("/{user_id}", response_model=UserRead)
def update_user(user_id: int, payload: UserUpdate, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=404, detail="Пользователь не найден")

    if payload.role.value != UserRole.brigadier.value:
        db.query(Project).filter(Project.brigadier_id == user.id).update(
            {Project.brigadier_id: None},
            synchronize_session=False,
        )

    if payload.role.value != UserRole.worker.value:
        db.query(Task).filter(Task.worker_id == user.id).update(
            {Task.worker_id: None},
            synchronize_session=False,
        )

    user.name = payload.name
    user.role = payload.role.value
    db.commit()
    db.refresh(user)
    return user


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(user_id: int, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=404, detail="Пользователь не найден")

    db.query(Project).filter(Project.brigadier_id == user.id).update(
        {Project.brigadier_id: None},
        synchronize_session=False,
    )
    db.query(Task).filter(Task.worker_id == user.id).update(
        {Task.worker_id: None},
        synchronize_session=False,
    )

    db.delete(user)
    db.commit()
