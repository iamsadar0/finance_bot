from datetime import date, datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class UserRole(str, Enum):
    manager = "manager"
    brigadier = "brigadier"
    worker = "worker"


class UserBase(BaseModel):
    name: str = Field(..., description="Имя пользователя", examples=["Анна Менеджер"])
    role: UserRole = Field(..., description="Роль пользователя", examples=["manager"])


class UserCreate(UserBase):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "name": "Анна Менеджер",
                "role": "manager",
            }
        }
    )


class UserUpdate(UserBase):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "name": "Борис Бригадир",
                "role": "brigadier",
            }
        }
    )


class UserRead(UserBase):
    id: int

    model_config = ConfigDict(from_attributes=True)


class ProjectBase(BaseModel):
    name: str = Field(..., description="Название объекта", examples=["Уборка офиса"])
    address: str = Field(..., description="Адрес объекта", examples=["ул. Ленина, 10"])
    status: str = Field("active", description="Статус объекта", examples=["active"])
    brigadier_id: int | None = Field(
        None,
        description="ID назначенного бригадира",
        examples=[2],
    )


class ProjectCreate(ProjectBase):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "name": "Уборка офиса",
                "address": "ул. Ленина, 10",
                "status": "active",
                "brigadier_id": 2,
            }
        }
    )


class ProjectUpdate(ProjectBase):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "name": "Склад",
                "address": "ул. Промышленная, 25",
                "status": "in_progress",
                "brigadier_id": 2,
            }
        }
    )


class ProjectRead(ProjectBase):
    id: int

    model_config = ConfigDict(from_attributes=True)


class TaskBase(BaseModel):
    project_id: int = Field(..., description="ID объекта", examples=[1])
    title: str = Field(..., description="Название работы", examples=["Задача по уборке"])
    description: str | None = Field(
        None,
        description="Описание работы",
        examples=["Уборка рабочих кабинетов и переговорной"],
    )
    status: str = Field("active", description="Статус работы", examples=["in_progress"])
    worker_id: int | None = Field(
        None,
        description="ID назначенного сотрудника",
        examples=[3],
    )


class PhotoType(str, Enum):
    before = "before"
    after = "after"


class PhotoBase(BaseModel):
    task_id: int = Field(..., description="ID задачи", examples=[1])
    url: str = Field(
        ...,
        description="URL фотографии",
        examples=["https://example.com/photos/task-1-before.jpg"],
    )
    type: PhotoType = Field(
        ...,
        description="Тип фотографии: до или после выполнения",
        examples=["before"],
    )


class PhotoCreate(PhotoBase):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "task_id": 1,
                "url": "https://example.com/photos/task-1-before.jpg",
                "type": "before",
            }
        }
    )


class PhotoRead(PhotoBase):
    id: int

    model_config = ConfigDict(from_attributes=True)


class TaskCreate(TaskBase):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "project_id": 1,
                "title": "Задача по уборке",
                "description": "Уборка рабочих кабинетов и переговорной",
                "status": "in_progress",
                "worker_id": 3,
            }
        }
    )


class TaskUpdate(TaskBase):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "project_id": 1,
                "title": "Мойка полов",
                "description": "Коридор и зона ресепшн",
                "status": "completed",
                "worker_id": 4,
            }
        }
    )


class TaskPatch(BaseModel):
    project_id: int | None = Field(None, description="ID объекта", examples=[1])
    title: str | None = Field(None, description="Название работы", examples=["Мойка полов"])
    description: str | None = Field(
        None,
        description="Описание работы",
        examples=["Работа завершена и проверена"],
    )
    status: str | None = Field(None, description="Статус работы", examples=["completed"])
    worker_id: int | None = Field(
        None,
        description="ID назначенного сотрудника",
        examples=[3],
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "status": "completed",
                "description": "Работа завершена и проверена",
            }
        }
    )


class TaskRead(TaskBase):
    id: int
    photos: list[PhotoRead] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


class ReportBase(BaseModel):
    project_id: int = Field(..., description="ID объекта", examples=[1])
    task_id: int = Field(..., description="ID работы", examples=[1])
    worker_id: int = Field(..., description="ID сотрудника", examples=[3])
    comment: str = Field(
        ...,
        description="Комментарий по выполненной работе",
        examples=["Рабочие кабинеты убраны, переговорная подготовлена к использованию"],
    )


class ReportCreate(ReportBase):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "project_id": 1,
                "task_id": 1,
                "worker_id": 3,
                "comment": "Рабочие кабинеты убраны, переговорная подготовлена к использованию",
            }
        }
    )


class ReportRead(ReportBase):
    id: int
    task_status: str | None = Field(
        None,
        description="Статус работы на момент просмотра отчета",
        examples=["completed"],
    )
    created_at: datetime = Field(
        ...,
        description="Дата выполнения и создания отчета",
    )

    model_config = ConfigDict(from_attributes=True)


class FinanceMode(str, Enum):
    simple = "simple"
    smart = "smart"


class FinanceChatRequest(BaseModel):
    telegram_user_id: int = Field(
        ...,
        description="Telegram user id, по нему хранится состояние диалога",
        examples=[123456789],
    )
    text: str = Field(
        ...,
        description="Текст сообщения пользователя",
        examples=["500 еда мороженое"],
    )
    force_category_review: bool = Field(
        False,
        description="Нужно ли принудительно уточнять категорию для однострочных трат в батче",
    )


class FinanceChatResponse(BaseModel):
    reply_text: str = Field(
        ...,
        description="Текст ответа, который бот показывает пользователю",
    )
    buttons: list[str] = Field(
        default_factory=list,
        description="Подсказки для reply keyboard в Telegram",
    )
    remove_keyboard: bool = Field(
        False,
        description="Нужно ли убрать reply keyboard после ответа",
    )


class FinanceProfileRead(BaseModel):
    telegram_user_id: int
    mode: FinanceMode
    onboarding_completed: bool
    onboarding_step: str | None
    pending_action: str | None
    current_balance: int
    mandatory_expenses_amount: int
    goal_saving_day: int | None
    safe_to_spend: int

    model_config = ConfigDict(from_attributes=True)


class FinanceProfileUpdate(BaseModel):
    mode: FinanceMode | None = None
    current_balance: int | None = Field(
        None,
        ge=0,
        description="Текущий баланс пользователя",
    )
    mandatory_expenses_amount: int | None = Field(
        None,
        ge=0,
        description="Общая сумма обязательных расходов за месяц",
    )
    goal_saving_day: int | None = Field(
        None,
        ge=1,
        le=31,
        description="День месяца для накоплений по целям",
    )


class FinanceMandatoryExpenseCreate(BaseModel):
    title: str = Field(
        ...,
        min_length=1,
        description="Название обязательного расхода",
        examples=["Аренда"],
    )
    monthly_amount: int = Field(
        ...,
        gt=0,
        description="Сумма обязательного расхода в месяц",
        examples=[35000],
    )
    billing_day: int = Field(
        ...,
        ge=1,
        le=31,
        description="День месяца списания",
        examples=[5],
    )


class FinanceMandatoryExpenseUpdate(BaseModel):
    title: str | None = Field(
        None,
        min_length=1,
        description="Новое название обязательного расхода",
    )
    monthly_amount: int | None = Field(
        None,
        gt=0,
        description="Новая сумма обязательного расхода",
    )
    billing_day: int | None = Field(
        None,
        ge=1,
        le=31,
        description="Новый день месяца списания",
    )


class FinanceMandatoryExpenseRead(BaseModel):
    id: int
    title: str
    monthly_amount: int
    billing_day: int

    model_config = ConfigDict(from_attributes=True)


class FinanceMandatoryExpensesSummary(BaseModel):
    items: list[FinanceMandatoryExpenseRead] = Field(default_factory=list)
    total_monthly_amount: int


class FinanceTransactionRead(BaseModel):
    id: int
    direction: str
    amount: int
    category: str
    note: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class FinanceTransactionsSummary(BaseModel):
    items: list[FinanceTransactionRead] = Field(default_factory=list)


class FinanceLastTransactionUpdate(BaseModel):
    amount: int | None = Field(
        None,
        gt=0,
        description="Новая сумма операции",
    )
    category: str | None = Field(
        None,
        min_length=1,
        description="Новая категория операции",
    )
    note: str | None = Field(
        None,
        description="Новая подкатегория или комментарий операции",
    )


class FinanceTransactionMutationResult(BaseModel):
    transaction: FinanceTransactionRead
    current_balance: int
    safe_to_spend: int


class FinanceTransactionUndoResult(BaseModel):
    transaction: FinanceTransactionRead
    current_balance: int
    safe_to_spend: int
    message: str


class FinanceCategoryTotal(BaseModel):
    category: str
    total_amount: int


class FinanceStatsRead(BaseModel):
    current_balance: int
    safe_to_spend: int
    mandatory_expenses_amount: int
    total_income: int
    total_expense: int
    active_goals_count: int
    total_goal_progress: int
    recent_transactions: list[FinanceTransactionRead] = Field(default_factory=list)
    expense_by_category: list[FinanceCategoryTotal] = Field(default_factory=list)


class FinanceGoalCreate(BaseModel):
    title: str = Field(
        ...,
        min_length=1,
        description="Название финансовой цели",
        examples=["Подушка безопасности"],
    )
    target_amount: int = Field(
        ...,
        gt=0,
        description="Целевая сумма накоплений",
        examples=[100000],
    )
    target_date: date | None = Field(
        None,
        description="Желаемый срок достижения цели",
    )
    planned_monthly_amount: int | None = Field(
        None,
        gt=0,
        description="Плановая сумма откладывания в месяц",
    )
    saving_day: int | None = Field(
        None,
        ge=1,
        le=31,
        description="День месяца для откладывания денег",
    )


class FinanceGoalUpdate(BaseModel):
    title: str | None = Field(
        None,
        min_length=1,
        description="Новое название цели",
    )
    target_amount: int | None = Field(
        None,
        gt=0,
        description="Новая целевая сумма",
    )
    target_date: date | None = Field(
        None,
        description="Новый срок цели",
    )
    planned_monthly_amount: int | None = Field(
        None,
        gt=0,
        description="Новая плановая сумма в месяц",
    )
    saving_day: int | None = Field(
        None,
        ge=1,
        le=31,
        description="Новый день месяца для накоплений",
    )


class FinanceGoalContributionCreate(BaseModel):
    amount: int = Field(
        ...,
        gt=0,
        description="Сумма пополнения цели",
        examples=[5000],
    )
    deduct_from_balance: bool = Field(
        True,
        description="Списывать ли сумму с текущего баланса",
    )


class FinanceGoalRead(BaseModel):
    id: int
    title: str
    target_amount: int
    current_amount: int
    target_date: date | None
    planned_monthly_amount: int | None
    saving_day: int | None
    remaining_amount: int
    progress_percent: int
    is_completed: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class FinanceGoalsSummary(BaseModel):
    items: list[FinanceGoalRead] = Field(default_factory=list)
    total_target_amount: int
    total_saved_amount: int


class FinanceGoalContributionResult(BaseModel):
    goal: FinanceGoalRead
    current_balance: int
    safe_to_spend: int


class FinanceReminderRead(BaseModel):
    telegram_user_id: int
    text: str


class FinanceReminderDispatchResult(BaseModel):
    items: list[FinanceReminderRead] = Field(default_factory=list)


class FinanceResetResponse(BaseModel):
    message: str
