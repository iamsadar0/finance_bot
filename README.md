# FastAPI Backend + Telegram Finance Bot MVP

В репозитории есть существующий FastAPI backend, а поверх него добавлен MVP Telegram-бота для учета финансов.

Бот общается как чат:

- ведет onboarding через диалог
- принимает сообщения вроде `500 еда мороженое`
- сам задает уточнения, если данных не хватает
- хранит состояние пользователя и баланс в SQLite
- не содержит бизнес-логики в Telegram-слое: бот ходит только в backend API

## Быстрый старт

1. Создать виртуальное окружение и установить зависимости:

```bash
cd /Users/iamsadar/Documents/KYB/backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

2. Запустить backend:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

3. Открыть API:

- Swagger UI: `http://127.0.0.1:8000/docs`
- OpenAPI JSON: `http://127.0.0.1:8000/openapi.json`

4. Запустить Telegram-бота:

```bash
cd /Users/iamsadar/Documents/KYB/backend
export TELEGRAM_BOT_TOKEN=your_token_here
export BACKEND_URL=http://127.0.0.1:8000
.venv/bin/python -m bot.main
```

## Finance bot MVP

Один backend endpoint:

- `POST /finance/chat`

Пример запроса:

```json
{
  "telegram_user_id": 123456789,
  "text": "500 еда мороженое"
}
```

Что уже умеет MVP:

- onboarding через чат с вопросами
- режимы `simple` и `smart`
- ввод расхода и дохода текстом
- уточнение `Это доход или расход?`, если пришла только сумма
- уточнение категории для новых подкатегорий, например `500 суши`
- ответ с балансом и `Можно тратить` для режима `smart`
- главное меню в Telegram
- статистика по операциям и категориям
- финансовые цели с пополнением из баланса
- пошаговое добавление обязательных расходов

Полезные команды в Telegram:

- `/reset` — сбросить только текущее состояние диалога и убрать старые кнопки
- `/reset_all` — полностью сбросить финансовый профиль и начать onboarding заново

4. Проверить backend smoke test:

```bash
.venv/bin/python scripts/smoke_test_api.py
```

Если backend нужен Android Emulator, оставьте порт `8000`: приложение обращается к нему как к `http://10.0.2.2:8000/`.

## База данных

- используется SQLite через SQLAlchemy
- таблицы создаются автоматически при старте приложения
- данные сохраняются в файл `backend/cleaning.db`
- включена проверка внешних ключей для SQLite
- если база пустая, автоматически добавляются demo-данные для `/docs`

## Миграция с in-memory в SQLite

Если у вас есть старые данные из in-memory-хранилища, сохраните их в JSON и запустите миграцию:

```bash
python scripts/migrate_inmemory_to_sqlite.py examples/legacy_in_memory.json
```

Формат snapshot-файла:

```json
{
  "users": [],
  "projects": [],
  "tasks": [],
  "photos": [],
  "reports": []
}
```

## Роли и доступ

- `manager` видит все проекты и все задачи
- `brigadier` видит только проекты, где он назначен как `brigadier_id`, и задачи этих проектов
- `worker` видит только задачи, где он назначен как `worker_id`

## Отчеты

- `GET /reports` — получить список отчетов
- `POST /reports` — создать отчет
- `GET /reports/project/{project_id}` — получить отчеты по проекту
- `GET /reports/worker/{worker_id}` — получить отчеты по сотруднику

Отчет включает:

- статус задачи
- дату выполнения в поле `created_at`
- комментарий сотрудника

## Фото задач

- `POST /photos/upload` — заглушка загрузки фото
- фото связаны с задачами и возвращаются в `GET /tasks/` и `GET /tasks/{task_id}`

Поля `Photo`:

- `id`
- `task_id`
- `url`
- `type` (`before` / `after`)

Для чтения данных используйте query-параметр `user_id`:

```text
GET /projects?user_id=1
GET /tasks?user_id=3
GET /projects/2?user_id=2
GET /tasks/5?user_id=3
```

При создании и обновлении:

- у проекта можно указать `brigadier_id`
- у задачи можно указать `worker_id`

## Android API contract

- `GET /projects`
- `POST /projects`
- `GET /tasks`
- `POST /tasks`
- `PATCH /tasks/{id}`
- `GET /reports`
- `POST /reports`

## Установка

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Запуск

Из папки `backend`:

```bash
uvicorn app.main:app --reload
```

API будет доступен по адресу `http://127.0.0.1:8000`.

Swagger UI:

```text
http://127.0.0.1:8000/docs
```

Demo-данные для Swagger:

- `user_id=1` — manager
- `user_id=2` — brigadier
- `user_id=3` — worker
- `user_id=4` — worker
- `project_id=1`, `project_id=2`
- `task_id=1`, `task_id=2`, `task_id=3`
- `photo_id=1`, `photo_id=2`, `photo_id=3`
- `report_id=1`, `report_id=2`

Проверка backend:

```bash
.venv/bin/python scripts/smoke_test_api.py
```
