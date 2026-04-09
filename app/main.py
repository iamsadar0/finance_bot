from contextlib import asynccontextmanager

from fastapi import FastAPI

from .database import init_db
from .routers import finance, photos, projects, reports, tasks, users
from .seed import seed_demo_data


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    seed_demo_data()
    yield


app = FastAPI(
    title="FastAPI backend for bots and operations",
    description=(
        "В проекте собраны API для операционных сценариев и Telegram-бота учета финансов.\n\n"
        "Сейчас доступны:\n"
        "- маршруты управления клининговыми объектами\n"
        "- `POST /finance/chat` для диалогового Telegram-бота\n\n"
        "Если база пустая, при старте автоматически создаются demo-данные для cleaning-модулей:\n"
        "- manager: user_id=1\n"
        "- brigadier: user_id=2\n"
        "- workers: user_id=3 и user_id=4\n"
        "- объекты: project_id=1 и project_id=2\n"
        "- работы: task_id=1, task_id=2, task_id=3\n"
        "- фото: photo_id=1, photo_id=2, photo_id=3\n"
        "- отчеты: report_id=1 и report_id=2"
    ),
    lifespan=lifespan,
)

app.include_router(users.router)
app.include_router(projects.router)
app.include_router(tasks.router)
app.include_router(photos.router)
app.include_router(reports.router)
app.include_router(finance.router)


@app.get("/")
def read_root():
    return {"message": "API запущен"}
