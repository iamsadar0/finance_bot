from calendar import monthrange
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import desc, func
from sqlalchemy.orm import Session

from ..database import get_db
from ..finance.service import (
    calculate_safe_to_spend,
    format_money,
    get_or_create_profile,
    process_chat_message,
)
from ..models import FinanceGoal, FinanceMandatoryExpense, FinanceProfile, FinanceTransaction
from ..schemas import (
    FinanceCategoryTotal,
    FinanceChatRequest,
    FinanceChatResponse,
    FinanceGoalContributionCreate,
    FinanceGoalContributionResult,
    FinanceGoalCreate,
    FinanceGoalRead,
    FinanceGoalUpdate,
    FinanceGoalsSummary,
    FinanceLastTransactionUpdate,
    FinanceMandatoryExpenseCreate,
    FinanceMandatoryExpenseUpdate,
    FinanceMandatoryExpensesSummary,
    FinanceProfileRead,
    FinanceProfileUpdate,
    FinanceReminderDispatchResult,
    FinanceReminderRead,
    FinanceResetResponse,
    FinanceStatsRead,
    FinanceTransactionRead,
    FinanceTransactionMutationResult,
    FinanceTransactionUndoResult,
    FinanceTransactionsSummary,
)


router = APIRouter(prefix="/finance", tags=["Финансы"])


@router.post(
    "/chat",
    response_model=FinanceChatResponse,
    summary="Обработать сообщение финансового бота",
    description=(
        "Единая точка входа для Telegram-бота.\n\n"
        "Принимает `telegram_user_id` и текст пользователя,\n"
        "сам ведет onboarding, парсит траты и возвращает готовый ответ."
    ),
)
def finance_chat(payload: FinanceChatRequest, db: Session = Depends(get_db)):
    return process_chat_message(
        db=db,
        telegram_user_id=payload.telegram_user_id,
        text=payload.text,
        force_category_review=payload.force_category_review,
    )


@router.get(
    "/profile/{telegram_user_id}",
    response_model=FinanceProfileRead,
    summary="Получить профиль пользователя финансового бота",
)
def get_finance_profile(telegram_user_id: int, db: Session = Depends(get_db)):
    profile, _ = get_or_create_profile(db, telegram_user_id)
    return profile


@router.patch(
    "/profile/{telegram_user_id}",
    response_model=FinanceProfileRead,
    summary="Обновить профиль пользователя финансового бота",
)
def update_finance_profile(
    telegram_user_id: int,
    payload: FinanceProfileUpdate,
    db: Session = Depends(get_db),
):
    profile, _ = get_or_create_profile(db, telegram_user_id)

    if payload.mode is not None:
        profile.mode = payload.mode.value
    if payload.current_balance is not None:
        profile.current_balance = payload.current_balance
    if payload.mandatory_expenses_amount is not None:
        profile.mandatory_expenses_amount = payload.mandatory_expenses_amount
    if payload.goal_saving_day is not None:
        profile.goal_saving_day = payload.goal_saving_day

    db.commit()
    db.refresh(profile)
    return profile


@router.get(
    "/profile/{telegram_user_id}/mandatory-expenses",
    response_model=FinanceMandatoryExpensesSummary,
    summary="Получить список обязательных расходов",
)
def list_mandatory_expenses(
    telegram_user_id: int,
    db: Session = Depends(get_db),
):
    profile, _ = get_or_create_profile(db, telegram_user_id)
    items = (
        db.query(FinanceMandatoryExpense)
        .filter(FinanceMandatoryExpense.profile_id == profile.id)
        .order_by(FinanceMandatoryExpense.id.asc())
        .all()
    )
    return FinanceMandatoryExpensesSummary(
        items=items,
        total_monthly_amount=profile.mandatory_expenses_amount,
    )


@router.post(
    "/profile/{telegram_user_id}/mandatory-expenses",
    response_model=FinanceMandatoryExpensesSummary,
    status_code=status.HTTP_201_CREATED,
    summary="Добавить обязательный расход",
)
def add_mandatory_expense(
    telegram_user_id: int,
    payload: FinanceMandatoryExpenseCreate,
    db: Session = Depends(get_db),
):
    profile, _ = get_or_create_profile(db, telegram_user_id)
    item = FinanceMandatoryExpense(
        profile_id=profile.id,
        title=payload.title.strip(),
        monthly_amount=payload.monthly_amount,
        billing_day=payload.billing_day,
    )
    db.add(item)
    db.flush()

    items = _list_mandatory_expenses(db, profile.id)
    profile.mandatory_expenses_amount = _mandatory_total(items)
    db.commit()
    db.refresh(profile)

    return FinanceMandatoryExpensesSummary(
        items=items,
        total_monthly_amount=profile.mandatory_expenses_amount,
    )


@router.patch(
    "/profile/{telegram_user_id}/mandatory-expenses/{expense_id}",
    response_model=FinanceMandatoryExpensesSummary,
    summary="Изменить обязательный расход",
)
def update_mandatory_expense(
    telegram_user_id: int,
    expense_id: int,
    payload: FinanceMandatoryExpenseUpdate,
    db: Session = Depends(get_db),
):
    profile, _ = get_or_create_profile(db, telegram_user_id)
    item = (
        db.query(FinanceMandatoryExpense)
        .filter(
            FinanceMandatoryExpense.profile_id == profile.id,
            FinanceMandatoryExpense.id == expense_id,
        )
        .first()
    )
    if item is None:
        raise HTTPException(status_code=404, detail="Обязательный расход не найден")

    if payload.title is not None:
        item.title = payload.title.strip()
    if payload.monthly_amount is not None:
        item.monthly_amount = payload.monthly_amount
    if payload.billing_day is not None:
        item.billing_day = payload.billing_day

    items = _list_mandatory_expenses(db, profile.id)
    profile.mandatory_expenses_amount = _mandatory_total(items)
    db.commit()
    db.refresh(profile)

    return FinanceMandatoryExpensesSummary(
        items=items,
        total_monthly_amount=profile.mandatory_expenses_amount,
    )


@router.delete(
    "/profile/{telegram_user_id}/mandatory-expenses/{expense_id}",
    response_model=FinanceMandatoryExpensesSummary,
    summary="Удалить обязательный расход",
)
def delete_mandatory_expense(
    telegram_user_id: int,
    expense_id: int,
    db: Session = Depends(get_db),
):
    profile, _ = get_or_create_profile(db, telegram_user_id)
    item = (
        db.query(FinanceMandatoryExpense)
        .filter(
            FinanceMandatoryExpense.profile_id == profile.id,
            FinanceMandatoryExpense.id == expense_id,
        )
        .first()
    )
    if item is None:
        raise HTTPException(status_code=404, detail="Обязательный расход не найден")

    db.delete(item)
    db.flush()
    items = _list_mandatory_expenses(db, profile.id)
    profile.mandatory_expenses_amount = _mandatory_total(items)
    db.commit()
    db.refresh(profile)

    return FinanceMandatoryExpensesSummary(
        items=items,
        total_monthly_amount=profile.mandatory_expenses_amount,
    )


@router.delete(
    "/profile/{telegram_user_id}/mandatory-expenses",
    response_model=FinanceMandatoryExpensesSummary,
    summary="Очистить обязательные расходы",
)
def clear_mandatory_expenses(
    telegram_user_id: int,
    db: Session = Depends(get_db),
):
    profile, _ = get_or_create_profile(db, telegram_user_id)
    (
        db.query(FinanceMandatoryExpense)
        .filter(FinanceMandatoryExpense.profile_id == profile.id)
        .delete(synchronize_session=False)
    )
    profile.mandatory_expenses_amount = 0
    db.commit()
    db.refresh(profile)

    return FinanceMandatoryExpensesSummary(items=[], total_monthly_amount=0)


@router.get(
    "/profile/{telegram_user_id}/transactions",
    response_model=FinanceTransactionsSummary,
    summary="Получить все операции пользователя",
)
def list_finance_transactions(
    telegram_user_id: int,
    db: Session = Depends(get_db),
):
    profile, _ = get_or_create_profile(db, telegram_user_id)
    items = (
        db.query(FinanceTransaction)
        .filter(FinanceTransaction.profile_id == profile.id)
        .order_by(desc(FinanceTransaction.created_at), desc(FinanceTransaction.id))
        .all()
    )
    return FinanceTransactionsSummary(items=items)


@router.patch(
    "/profile/{telegram_user_id}/transactions/last",
    response_model=FinanceTransactionMutationResult,
    summary="Изменить последнюю операцию",
)
def update_last_finance_transaction(
    telegram_user_id: int,
    payload: FinanceLastTransactionUpdate,
    db: Session = Depends(get_db),
):
    profile, _ = get_or_create_profile(db, telegram_user_id)
    transaction = (
        db.query(FinanceTransaction)
        .filter(FinanceTransaction.profile_id == profile.id)
        .order_by(desc(FinanceTransaction.created_at), desc(FinanceTransaction.id))
        .first()
    )
    if transaction is None:
        raise HTTPException(status_code=404, detail="Пока нет операций для редактирования.")

    old_delta = transaction.amount if transaction.direction == "income" else -transaction.amount
    new_amount = payload.amount if payload.amount is not None else transaction.amount
    new_delta = new_amount if transaction.direction == "income" else -new_amount
    projected_balance = profile.current_balance - old_delta + new_delta
    if projected_balance < 0:
        raise HTTPException(
            status_code=400,
            detail=(
                "❌ Недостаточно средств\n"
                f"У тебя: {format_money(profile.current_balance)}\n"
                f"После исправления баланс станет: {format_money(projected_balance)}"
            ),
        )

    transaction.amount = new_amount
    if payload.category is not None:
        transaction.category = payload.category.strip()
    if payload.note is not None:
        normalized_note = payload.note.strip()
        transaction.note = normalized_note or None

    profile.current_balance = projected_balance
    db.commit()
    db.refresh(transaction)
    db.refresh(profile)

    return FinanceTransactionMutationResult(
        transaction=transaction,
        current_balance=profile.current_balance,
        safe_to_spend=profile.safe_to_spend,
    )


@router.delete(
    "/profile/{telegram_user_id}/transactions/last",
    response_model=FinanceTransactionUndoResult,
    summary="Отменить последнюю операцию",
)
def undo_last_finance_transaction(
    telegram_user_id: int,
    db: Session = Depends(get_db),
):
    profile, _ = get_or_create_profile(db, telegram_user_id)
    transaction = (
        db.query(FinanceTransaction)
        .filter(FinanceTransaction.profile_id == profile.id)
        .order_by(desc(FinanceTransaction.created_at), desc(FinanceTransaction.id))
        .first()
    )
    if transaction is None:
        raise HTTPException(status_code=404, detail="Пока нет операций для отмены.")

    reverse_delta = -transaction.amount if transaction.direction == "income" else transaction.amount
    projected_balance = profile.current_balance + reverse_delta
    if projected_balance < 0:
        raise HTTPException(
            status_code=400,
            detail=(
                "❌ Не могу отменить последнюю операцию\n"
                f"После отмены баланс станет: {format_money(projected_balance)}"
            ),
        )

    snapshot = FinanceTransactionRead.model_validate(transaction)
    profile.current_balance = projected_balance
    db.delete(transaction)
    db.commit()
    db.refresh(profile)

    return FinanceTransactionUndoResult(
        transaction=snapshot,
        current_balance=profile.current_balance,
        safe_to_spend=profile.safe_to_spend,
        message="Последняя операция отменена.",
    )


@router.get(
    "/profile/{telegram_user_id}/stats",
    response_model=FinanceStatsRead,
    summary="Получить сводную статистику по финансам",
)
def get_finance_stats(
    telegram_user_id: int,
    db: Session = Depends(get_db),
):
    profile, _ = get_or_create_profile(db, telegram_user_id)

    recent_transactions = (
        db.query(FinanceTransaction)
        .filter(FinanceTransaction.profile_id == profile.id)
        .order_by(desc(FinanceTransaction.created_at), desc(FinanceTransaction.id))
        .limit(5)
        .all()
    )

    totals = (
        db.query(
            FinanceTransaction.direction,
            func.coalesce(func.sum(FinanceTransaction.amount), 0).label("total_amount"),
        )
        .filter(FinanceTransaction.profile_id == profile.id)
        .group_by(FinanceTransaction.direction)
        .all()
    )
    totals_by_direction = {
        row.direction: int(row.total_amount or 0)
        for row in totals
    }

    expense_by_category_rows = (
        db.query(
            FinanceTransaction.category,
            func.coalesce(func.sum(FinanceTransaction.amount), 0).label("total_amount"),
        )
        .filter(
            FinanceTransaction.profile_id == profile.id,
            FinanceTransaction.direction == "expense",
        )
        .group_by(FinanceTransaction.category)
        .order_by(desc("total_amount"), FinanceTransaction.category.asc())
        .all()
    )

    goals = (
        db.query(FinanceGoal)
        .filter(FinanceGoal.profile_id == profile.id)
        .order_by(FinanceGoal.id.asc())
        .all()
    )

    return FinanceStatsRead(
        current_balance=profile.current_balance,
        safe_to_spend=profile.safe_to_spend,
        mandatory_expenses_amount=profile.mandatory_expenses_amount,
        total_income=totals_by_direction.get("income", 0),
        total_expense=totals_by_direction.get("expense", 0),
        active_goals_count=sum(0 if goal.is_completed else 1 for goal in goals),
        total_goal_progress=sum(goal.current_amount for goal in goals),
        recent_transactions=recent_transactions,
        expense_by_category=[
            FinanceCategoryTotal(
                category=row.category,
                total_amount=int(row.total_amount or 0),
            )
            for row in expense_by_category_rows
        ],
    )


@router.get(
    "/profile/{telegram_user_id}/goals",
    response_model=FinanceGoalsSummary,
    summary="Получить список целей",
)
def list_finance_goals(
    telegram_user_id: int,
    db: Session = Depends(get_db),
):
    profile, _ = get_or_create_profile(db, telegram_user_id)
    goals = (
        db.query(FinanceGoal)
        .filter(FinanceGoal.profile_id == profile.id)
        .order_by(FinanceGoal.id.asc())
        .all()
    )
    return FinanceGoalsSummary(
        items=goals,
        total_target_amount=sum(goal.target_amount for goal in goals),
        total_saved_amount=sum(goal.current_amount for goal in goals),
    )


@router.post(
    "/profile/{telegram_user_id}/goals",
    response_model=FinanceGoalRead,
    status_code=status.HTTP_201_CREATED,
    summary="Создать новую финансовую цель",
)
def create_finance_goal(
    telegram_user_id: int,
    payload: FinanceGoalCreate,
    db: Session = Depends(get_db),
):
    profile, _ = get_or_create_profile(db, telegram_user_id)
    goal = FinanceGoal(
        profile_id=profile.id,
        title=payload.title.strip(),
        target_amount=payload.target_amount,
        current_amount=0,
        target_date=payload.target_date,
        planned_monthly_amount=payload.planned_monthly_amount,
        saving_day=payload.saving_day,
    )
    if payload.saving_day is not None:
        profile.goal_saving_day = payload.saving_day
    db.add(goal)
    db.commit()
    db.refresh(goal)
    return goal


@router.patch(
    "/profile/{telegram_user_id}/goals/{goal_id}",
    response_model=FinanceGoalRead,
    summary="Изменить цель",
)
def update_finance_goal(
    telegram_user_id: int,
    goal_id: int,
    payload: FinanceGoalUpdate,
    db: Session = Depends(get_db),
):
    profile, _ = get_or_create_profile(db, telegram_user_id)
    goal = (
        db.query(FinanceGoal)
        .filter(
            FinanceGoal.profile_id == profile.id,
            FinanceGoal.id == goal_id,
        )
        .first()
    )
    if goal is None:
        raise HTTPException(status_code=404, detail="Цель не найдена")

    if payload.title is not None:
        goal.title = payload.title.strip()
    if payload.target_amount is not None:
        if payload.target_amount < goal.current_amount:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Новая сумма цели не может быть меньше уже отложенного.\n"
                    f"Уже отложено: {format_money(goal.current_amount)}"
                ),
            )
        goal.target_amount = payload.target_amount
    if payload.target_date is not None:
        goal.target_date = payload.target_date
    if payload.planned_monthly_amount is not None:
        goal.planned_monthly_amount = payload.planned_monthly_amount
    if payload.saving_day is not None:
        goal.saving_day = payload.saving_day
        profile.goal_saving_day = payload.saving_day

    db.commit()
    db.refresh(goal)
    return goal


@router.delete(
    "/profile/{telegram_user_id}/goals/{goal_id}",
    response_model=FinanceResetResponse,
    summary="Удалить цель",
)
def delete_finance_goal(
    telegram_user_id: int,
    goal_id: int,
    db: Session = Depends(get_db),
):
    profile, _ = get_or_create_profile(db, telegram_user_id)
    goal = (
        db.query(FinanceGoal)
        .filter(
            FinanceGoal.profile_id == profile.id,
            FinanceGoal.id == goal_id,
        )
        .first()
    )
    if goal is None:
        raise HTTPException(status_code=404, detail="Цель не найдена")

    db.delete(goal)
    db.commit()
    return FinanceResetResponse(message="Цель удалена.")


@router.post(
    "/profile/{telegram_user_id}/goals/{goal_id}/contributions",
    response_model=FinanceGoalContributionResult,
    summary="Пополнить финансовую цель",
)
def contribute_to_finance_goal(
    telegram_user_id: int,
    goal_id: int,
    payload: FinanceGoalContributionCreate,
    db: Session = Depends(get_db),
):
    profile, _ = get_or_create_profile(db, telegram_user_id)
    goal = (
        db.query(FinanceGoal)
        .filter(
            FinanceGoal.profile_id == profile.id,
            FinanceGoal.id == goal_id,
        )
        .first()
    )
    if goal is None:
        raise HTTPException(status_code=404, detail="Цель не найдена")

    if payload.amount > profile.safe_to_spend:
        raise HTTPException(
            status_code=400,
            detail=(
                "❌ Недостаточно средств\n"
                f"У тебя: {format_money(profile.safe_to_spend)}\n"
                f"Нужно: {format_money(payload.amount)}"
            ),
        )

    goal.current_amount += payload.amount
    db.commit()
    db.refresh(goal)
    db.refresh(profile)

    return FinanceGoalContributionResult(
        goal=goal,
        current_balance=profile.current_balance,
        safe_to_spend=calculate_safe_to_spend(db, telegram_user_id),
    )


@router.post(
    "/reminders/dispatch",
    response_model=FinanceReminderDispatchResult,
    summary="Собрать и пометить напоминания по обязательным расходам",
)
def dispatch_finance_reminders(db: Session = Depends(get_db)):
    today = date.today()
    tomorrow = today + timedelta(days=1)
    items: list[FinanceReminderRead] = []

    expenses = (
        db.query(FinanceMandatoryExpense)
        .join(FinanceProfile, FinanceMandatoryExpense.profile_id == FinanceProfile.id)
        .order_by(FinanceMandatoryExpense.profile_id.asc(), FinanceMandatoryExpense.id.asc())
        .all()
    )

    for expense in expenses:
        due_today = _expense_due_date(today.year, today.month, expense.billing_day)
        due_tomorrow = _expense_due_date(
            tomorrow.year,
            tomorrow.month,
            expense.billing_day,
        )

        if due_tomorrow == tomorrow and expense.last_reminder_sent_for != due_tomorrow:
            items.append(
                FinanceReminderRead(
                    telegram_user_id=expense.profile.telegram_user_id,
                    text=(
                        "🔔 Завтра обязательный расход\n"
                        f"{expense.title} — {format_money(expense.monthly_amount)}\n"
                        f"Дата списания: {due_tomorrow.day} число"
                    ),
                )
            )
            expense.last_reminder_sent_for = due_tomorrow

        if due_today == today and expense.last_due_sent_for != due_today:
            _apply_mandatory_auto_charge(db, expense, due_today)
            items.append(
                FinanceReminderRead(
                    telegram_user_id=expense.profile.telegram_user_id,
                    text=(
                        "🔔 Сегодня обязательный расход\n"
                        f"{expense.title} — {format_money(expense.monthly_amount)}\n"
                        f"Дата списания: {due_today.day} число\n"
                        "Списал автоматически"
                    ),
                )
            )
            expense.last_due_sent_for = due_today

    for profile in (
        db.query(FinanceProfile)
        .filter(FinanceProfile.onboarding_completed.is_(True))
        .order_by(FinanceProfile.id.asc())
        .all()
    ):
        summary_text = _build_monthly_summary_text(db, profile, today)
        if summary_text is None:
            continue
        previous_month_start = _previous_month_start(today)
        if profile.last_monthly_summary_sent_for == previous_month_start:
            continue
        items.append(
            FinanceReminderRead(
                telegram_user_id=profile.telegram_user_id,
                text=summary_text,
            )
        )
        profile.last_monthly_summary_sent_for = previous_month_start

    db.commit()
    return FinanceReminderDispatchResult(items=items)


@router.post(
    "/profile/{telegram_user_id}/reset-all",
    response_model=FinanceResetResponse,
    summary="Полностью сбросить финансовый профиль пользователя",
)
def reset_finance_profile(
    telegram_user_id: int,
    db: Session = Depends(get_db),
):
    profile = (
        db.query(FinanceProfile)
        .filter(FinanceProfile.telegram_user_id == telegram_user_id)
        .first()
    )
    if profile is None:
        return FinanceResetResponse(message="Сохранять было нечего. Начнем заново.")

    db.delete(profile)
    db.commit()
    return FinanceResetResponse(message="Финансовый профиль полностью сброшен.")


def _list_mandatory_expenses(db: Session, profile_id: int) -> list[FinanceMandatoryExpense]:
    return (
        db.query(FinanceMandatoryExpense)
        .filter(FinanceMandatoryExpense.profile_id == profile_id)
        .order_by(FinanceMandatoryExpense.billing_day.asc(), FinanceMandatoryExpense.id.asc())
        .all()
    )


def _mandatory_total(items: list[FinanceMandatoryExpense]) -> int:
    return sum(item.monthly_amount for item in items)


def _expense_due_date(year: int, month: int, billing_day: int) -> date:
    last_day = monthrange(year, month)[1]
    return date(year, month, min(max(billing_day, 1), last_day))


def _apply_mandatory_auto_charge(
    db: Session,
    expense: FinanceMandatoryExpense,
    due_date: date,
) -> None:
    if expense.last_auto_charged_for == due_date:
        return

    expense.profile.current_balance -= expense.monthly_amount
    db.add(
        FinanceTransaction(
            profile_id=expense.profile_id,
            direction="expense",
            amount=expense.monthly_amount,
            category="Обязательные расходы",
            note=f"{expense.title} ({due_date.day} число)",
        )
    )
    expense.last_auto_charged_for = due_date


def _build_monthly_summary_text(
    db: Session,
    profile: FinanceProfile,
    today: date,
) -> str | None:
    if today.day != 1:
        return None

    month_start = _previous_month_start(today)
    current_month_start = date(today.year, today.month, 1)
    transactions = (
        db.query(FinanceTransaction)
        .filter(
            FinanceTransaction.profile_id == profile.id,
            FinanceTransaction.created_at >= month_start,
            FinanceTransaction.created_at < current_month_start,
        )
        .order_by(FinanceTransaction.created_at.asc(), FinanceTransaction.id.asc())
        .all()
    )
    if not transactions:
        return None

    total_income = sum(item.amount for item in transactions if item.direction == "income")
    total_expense = sum(item.amount for item in transactions if item.direction == "expense")
    total_mandatory = sum(
        item.amount
        for item in transactions
        if item.direction == "expense" and item.category == "Обязательные расходы"
    )
    net_result = total_income - total_expense

    lines = [
        f"📅 Итог за {_month_label(month_start)}",
        f"📈 Доходы: {format_money(total_income)}",
        f"📉 Расходы: {format_money(total_expense)}",
        f"📌 Обязательные: {format_money(total_mandatory)}",
    ]
    if net_result >= 0:
        lines.append(f"💰 Удалось сохранить: {format_money(net_result)}")
    else:
        lines.append(f"⚠️ Итог месяца: -{format_money(abs(net_result))}")
    return "\n".join(lines)


def _previous_month_start(today: date) -> date:
    current_month_start = date(today.year, today.month, 1)
    previous_month_end = current_month_start - timedelta(days=1)
    return date(previous_month_end.year, previous_month_end.month, 1)


def _month_label(value: date) -> str:
    month_names = {
        1: "январь",
        2: "февраль",
        3: "март",
        4: "апрель",
        5: "май",
        6: "июнь",
        7: "июль",
        8: "август",
        9: "сентябрь",
        10: "октябрь",
        11: "ноябрь",
        12: "декабрь",
    }
    return f"{month_names[value.month]} {value.year}"
