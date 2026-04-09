from __future__ import annotations

from datetime import date, datetime, timedelta
import math

from aiogram import F, Router
from aiogram.filters import Command, CommandStart, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, ReplyKeyboardMarkup

from .api import BotApiError, FinanceApiClient
from .keyboards import (
    BACK,
    BACK_TO_MENU,
    CANCEL,
    DONE,
    EDIT_AMOUNT,
    EDIT_CATEGORY,
    EDIT_TITLE,
    GOALS_ADD,
    GOALS_MANAGE,
    GOALS_TOP_UP,
    GOAL_DELETE,
    GOAL_EDIT_DATE,
    GOAL_EDIT_TARGET,
    GOAL_EDIT_TITLE,
    GOAL_NEW_DAY,
    GOAL_PLAN_EASY,
    GOAL_PLAN_FAST,
    GOAL_PLAN_MANUAL,
    GOAL_PLAN_MEDIUM,
    GOAL_SAME_DAY,
    GOAL_TERM_1_MONTH,
    GOAL_TERM_1_YEAR,
    GOAL_TERM_3_MONTHS,
    GOAL_TERM_6_MONTHS,
    GOAL_TERM_CUSTOM_DATE,
    MANDATORY_ADD,
    MANDATORY_DELETE,
    MANDATORY_EDIT_AMOUNT,
    MANDATORY_EDIT_DAY,
    MANDATORY_EDIT_TITLE,
    MANDATORY_MANAGE,
    MENU_ADD_EXPENSE,
    MENU_ADD_INCOME,
    MENU_ALL_OPERATIONS,
    MENU_EDIT_LAST,
    MENU_GOALS,
    MENU_MANDATORY,
    MENU_SETTINGS,
    MENU_STATS,
    MENU_TOTAL,
    MODE_SIMPLE,
    MODE_SMART,
    NO,
    OPERATIONS_ALL,
    OPERATIONS_MONTH,
    OPERATIONS_TODAY,
    OPERATIONS_WEEK,
    RETRY_AMOUNT,
    SETTINGS_CHANGE_BALANCE,
    SETTINGS_CHANGE_GOALS,
    SETTINGS_CHANGE_MANDATORY,
    SETTINGS_CHANGE_MODE,
    SETTINGS_EDIT_LAST,
    SETTINGS_RESET_ALL,
    YES,
    cancel_keyboard,
    done_cancel_keyboard,
    edit_last_keyboard,
    goal_actions_keyboard,
    goal_plan_keyboard,
    goal_saving_day_keyboard,
    goal_term_keyboard,
    goals_keyboard,
    main_menu_keyboard,
    mandatory_actions_keyboard,
    mandatory_keyboard,
    mode_keyboard,
    operations_keyboard,
    remove_keyboard,
    retry_cancel_keyboard,
    settings_keyboard,
    temporary_keyboard,
    yes_no_keyboard,
)
from .states import FinanceBotState
from app.finance.parser import split_message_lines


DEFAULT_CATEGORY_CHOICES = [
    "Еда",
    "Транспорт",
    "Дом",
    "Здоровье",
    "Развлечения",
    "Прочее",
]


def create_router(api: FinanceApiClient) -> Router:
    router = Router()

    @router.message(CommandStart())
    async def start_command(message: Message, state: FSMContext) -> None:
        await state.clear()
        await _send_backend_message(api=api, message=message, state=state, text="/start")

    @router.message(Command("mode"))
    async def mode_command(message: Message, state: FSMContext) -> None:
        await _start_mode_flow(api, message, state, origin="menu")

    @router.message(F.text == MENU_ADD_EXPENSE)
    async def add_expense_entry(message: Message, state: FSMContext) -> None:
        await state.set_state(FinanceBotState.waiting_expense_text)
        await message.answer(
            "Напиши расход:\n\n"
            "Пример:\n"
            "900 еда торт\n\n"
            "где:\n"
            "еда — категория\n"
            "торт — подкатегория",
            reply_markup=cancel_keyboard(),
        )

    @router.message(F.text == MENU_ADD_INCOME)
    async def add_income_entry(message: Message, state: FSMContext) -> None:
        await state.set_state(FinanceBotState.waiting_income_text)
        await message.answer(
            "Напиши доход:\n\n"
            "Пример:\n"
            "+40 000\n\n"
            "Описание можно добавить, но не обязательно.",
            reply_markup=cancel_keyboard(),
        )

    @router.message(F.text == MENU_MANDATORY)
    async def mandatory_entry(message: Message, state: FSMContext) -> None:
        if not await _ensure_smart_mode(api, message):
            return
        await _show_mandatory_overview(api, message, state)

    @router.message(F.text == MENU_STATS)
    async def stats_entry(message: Message, state: FSMContext) -> None:
        if not await _ensure_smart_mode(api, message):
            return
        await state.clear()
        await _show_statistics(api, message)

    @router.message(F.text == MENU_ALL_OPERATIONS)
    async def operations_entry(message: Message, state: FSMContext) -> None:
        await _show_operations(api, message, state, period=OPERATIONS_ALL)

    @router.message(F.text == MENU_TOTAL)
    async def total_entry(message: Message, state: FSMContext) -> None:
        await _show_total(api, message, state)

    @router.message(F.text == MENU_GOALS)
    async def goals_entry(message: Message, state: FSMContext) -> None:
        if not await _ensure_smart_mode(api, message):
            return
        await state.clear()
        await _show_goals_menu(api, message)

    @router.message(F.text == MENU_EDIT_LAST)
    async def edit_last_entry(message: Message, state: FSMContext) -> None:
        await _show_edit_last(api, message, state, origin="menu")

    @router.message(F.text == MENU_SETTINGS)
    async def settings_entry(message: Message, state: FSMContext) -> None:
        await _show_settings(api, message, state)

    @router.message(F.text == SETTINGS_CHANGE_BALANCE)
    async def change_balance_entry(message: Message, state: FSMContext) -> None:
        await state.set_state(FinanceBotState.waiting_balance_value)
        await message.answer(
            "Введи новый баланс.\nНапример: 64 000",
            reply_markup=temporary_keyboard([BACK, CANCEL], width=1),
        )

    @router.message(F.text == SETTINGS_CHANGE_MANDATORY)
    async def change_mandatory_entry(message: Message, state: FSMContext) -> None:
        if not await _ensure_smart_mode(api, message, from_settings=True):
            return
        await _show_mandatory_overview(api, message, state)

    @router.message(F.text == SETTINGS_CHANGE_GOALS)
    async def change_goals_entry(message: Message, state: FSMContext) -> None:
        if not await _ensure_smart_mode(api, message, from_settings=True):
            return
        await _start_goal_management(api, message, state, origin="settings")

    @router.message(F.text == SETTINGS_CHANGE_MODE)
    async def settings_change_mode_entry(message: Message, state: FSMContext) -> None:
        await _start_mode_flow(api, message, state, origin="settings")

    @router.message(F.text == SETTINGS_EDIT_LAST)
    async def settings_edit_last_entry(message: Message, state: FSMContext) -> None:
        await _show_edit_last(api, message, state, origin="settings")

    @router.message(F.text == SETTINGS_RESET_ALL)
    async def settings_reset_all_entry(message: Message, state: FSMContext) -> None:
        await _handle_reset_all(api, message, state)

    @router.message(F.text == GOALS_ADD)
    async def goals_add_entry(message: Message, state: FSMContext) -> None:
        await state.set_state(FinanceBotState.waiting_goal_title)
        await message.answer("Как назвать цель?", reply_markup=cancel_keyboard())

    @router.message(F.text == GOALS_TOP_UP)
    async def goals_top_up_entry(message: Message, state: FSMContext) -> None:
        await _start_goal_topup_flow(api, message, state)

    @router.message(F.text == GOALS_MANAGE)
    async def goals_manage_entry(message: Message, state: FSMContext) -> None:
        await _start_goal_management(api, message, state, origin="goals")

    @router.message(F.text == MANDATORY_ADD)
    async def mandatory_add_entry(message: Message, state: FSMContext) -> None:
        await _start_mandatory_add_flow(api, message, state)

    @router.message(F.text == MANDATORY_MANAGE)
    async def mandatory_manage_entry(message: Message, state: FSMContext) -> None:
        await _start_mandatory_manage_flow(api, message, state)

    @router.message(StateFilter(FinanceBotState.waiting_mode))
    async def handle_mode_choice(message: Message, state: FSMContext) -> None:
        if not message.text or not message.from_user:
            return

        origin = str((await state.get_data()).get("mode_origin", "menu"))
        if message.text in {BACK, CANCEL, BACK_TO_MENU}:
            await _return_from_mode(api, message, state, origin)
            return

        normalized = message.text.strip().lower()
        if normalized not in {MODE_SIMPLE.lower(), MODE_SMART.lower()}:
            await message.answer("Выбери режим кнопкой.", reply_markup=mode_keyboard())
            return

        mode = "simple" if normalized == MODE_SIMPLE.lower() else "smart"
        try:
            await api.update_profile(message.from_user.id, mode=mode)
        except BotApiError as error:
            await _show_api_error(message, error, reply_markup=mode_keyboard())
            return

        await state.clear()
        if mode == "simple":
            text = (
                "🟢 Простой режим\n\n"
                "Ты можешь писать так:\n\n"
                "900 еда торт — это расход\n"
                "+40 000 — это доход\n\n"
                "Я автоматически всё распознаю и запишу"
            )
        else:
            text = (
                "🔵 Умный режим\n"
                "Теперь доступно:\n"
                "— контроль бюджета\n"
                "— расчёт доступных денег\n"
                "— рекомендации"
            )
        await message.answer(text, reply_markup=main_menu_keyboard(mode))

    @router.message(StateFilter(FinanceBotState.waiting_expense_text))
    async def handle_expense_text(message: Message, state: FSMContext) -> None:
        if not message.text:
            return
        if message.text in {CANCEL, BACK, BACK_TO_MENU}:
            await _show_home(api, message, state)
            return

        await state.clear()
        await _process_backend_lines(
            api=api,
            message=message,
            state=state,
            raw_text=message.text,
            transform=_coerce_expense_text,
        )

    @router.message(StateFilter(FinanceBotState.waiting_income_text))
    async def handle_income_text(message: Message, state: FSMContext) -> None:
        if not message.text:
            return
        if message.text in {CANCEL, BACK, BACK_TO_MENU}:
            await _show_home(api, message, state)
            return

        await state.clear()
        await _process_backend_lines(
            api=api,
            message=message,
            state=state,
            raw_text=message.text,
            transform=_coerce_income_text,
        )

    @router.message(StateFilter(FinanceBotState.waiting_mandatory_entry))
    async def handle_mandatory_entry(message: Message, state: FSMContext) -> None:
        if not message.text or not message.from_user:
            return

        data = await state.get_data()
        origin = str(data.get("mandatory_origin", "menu"))

        if message.text in {CANCEL, BACK, BACK_TO_MENU}:
            await _cancel_mandatory_add(api, message, state, origin)
            return

        if message.text == DONE:
            await _finish_mandatory_flow(api, message, state)
            return

        if not data.get("mandatory_started"):
            if origin == "onboarding":
                try:
                    await api.clear_mandatory_expenses(message.from_user.id)
                except BotApiError as error:
                    await _show_api_error(message, error, reply_markup=done_cancel_keyboard())
                    return
            await state.update_data(mandatory_started=True)

        added_items: list[tuple[str, int, int]] = []
        summary: dict | None = None
        for line in split_message_lines(message.text):
            parsed = _parse_named_amount_day(line)
            if parsed is None:
                await message.answer(
                    "Нужен формат: название сумма день\n"
                    "Например: квартира 12000 5\n\n"
                    "где день — это число месяца, когда нужно оплатить "
                    "(например, 5 число каждого месяца)",
                    reply_markup=done_cancel_keyboard(),
                )
                return

            title, amount, billing_day = parsed
            try:
                summary = await api.add_mandatory_expense(
                    message.from_user.id,
                    title=title,
                    monthly_amount=amount,
                    billing_day=billing_day,
                )
            except BotApiError as error:
                await _show_api_error(message, error, reply_markup=done_cancel_keyboard())
                return
            added_items.append((title, amount, billing_day))

        if summary is None:
            return

        lines = ["✅ Добавлено"]
        for title, amount, billing_day in added_items:
            lines.append(f"* {title} — {_format_money(amount)} ({billing_day} число)")
        lines.append(f"Итого: {_format_money(summary['total_monthly_amount'])}")
        await message.answer("\n".join(lines), reply_markup=done_cancel_keyboard())

    @router.message(StateFilter(FinanceBotState.waiting_mandatory_manage_pick))
    async def handle_mandatory_manage_pick(message: Message, state: FSMContext) -> None:
        if not message.text:
            return
        if message.text in {BACK, CANCEL, BACK_TO_MENU}:
            await _show_mandatory_overview(api, message, state)
            return

        expense_id = _parse_item_button(message.text)
        buttons = list((await state.get_data()).get("mandatory_buttons", []))
        if expense_id is None:
            await message.answer(
                "Выбери расход кнопкой.",
                reply_markup=temporary_keyboard(buttons + [BACK], width=1),
            )
            return

        await state.update_data(selected_mandatory_id=expense_id)
        await state.set_state(FinanceBotState.waiting_mandatory_manage_action)
        await _show_selected_mandatory(api, message, state, expense_id)

    @router.message(StateFilter(FinanceBotState.waiting_mandatory_manage_action))
    async def handle_mandatory_manage_action(message: Message, state: FSMContext) -> None:
        if not message.text:
            return

        if message.text == BACK:
            await _start_mandatory_manage_flow(api, message, state)
            return
        if message.text in {CANCEL, BACK_TO_MENU}:
            await _show_mandatory_overview(api, message, state)
            return

        mapping = {
            MANDATORY_EDIT_TITLE: FinanceBotState.waiting_mandatory_edit_title,
            MANDATORY_EDIT_AMOUNT: FinanceBotState.waiting_mandatory_edit_amount,
            MANDATORY_EDIT_DAY: FinanceBotState.waiting_mandatory_edit_day,
            MANDATORY_DELETE: FinanceBotState.waiting_mandatory_delete_confirm,
        }
        next_state = mapping.get(message.text)
        if next_state is None:
            await message.answer("Выбери действие кнопкой.", reply_markup=mandatory_actions_keyboard())
            return

        await state.set_state(next_state)
        if message.text == MANDATORY_EDIT_TITLE:
            prompt = "Введи новое название."
        elif message.text == MANDATORY_EDIT_AMOUNT:
            prompt = "Введи новую сумму."
        elif message.text == MANDATORY_EDIT_DAY:
            prompt = "Введи новый день месяца.\nНапример: 10"
        else:
            prompt = "Удалить этот обязательный расход?"
        await message.answer(
            prompt,
            reply_markup=yes_no_keyboard() if message.text == MANDATORY_DELETE else temporary_keyboard([BACK, CANCEL], width=1),
        )

    @router.message(StateFilter(FinanceBotState.waiting_mandatory_edit_title))
    async def handle_mandatory_edit_title(message: Message, state: FSMContext) -> None:
        await _handle_mandatory_patch(api, message, state, field="title")

    @router.message(StateFilter(FinanceBotState.waiting_mandatory_edit_amount))
    async def handle_mandatory_edit_amount(message: Message, state: FSMContext) -> None:
        await _handle_mandatory_patch(api, message, state, field="amount")

    @router.message(StateFilter(FinanceBotState.waiting_mandatory_edit_day))
    async def handle_mandatory_edit_day(message: Message, state: FSMContext) -> None:
        await _handle_mandatory_patch(api, message, state, field="day")

    @router.message(StateFilter(FinanceBotState.waiting_mandatory_delete_confirm))
    async def handle_mandatory_delete_confirm(message: Message, state: FSMContext) -> None:
        if not message.text or not message.from_user:
            return
        if message.text in {BACK, CANCEL, BACK_TO_MENU, NO}:
            expense_id = int((await state.get_data()).get("selected_mandatory_id", 0))
            await state.set_state(FinanceBotState.waiting_mandatory_manage_action)
            await _show_selected_mandatory(api, message, state, expense_id)
            return
        if message.text != YES:
            await message.answer("Подтверди кнопкой.", reply_markup=yes_no_keyboard())
            return

        expense_id = int((await state.get_data()).get("selected_mandatory_id", 0))
        try:
            await api.delete_mandatory_expense(message.from_user.id, expense_id)
        except BotApiError as error:
            await _show_api_error(message, error, reply_markup=mandatory_actions_keyboard())
            return

        await _show_mandatory_overview(api, message, state, prefix="✅ Обязательный расход удалён\n")

    @router.message(StateFilter(FinanceBotState.waiting_operations_period))
    async def handle_operations_period(message: Message, state: FSMContext) -> None:
        if not message.text:
            return
        if message.text in {CANCEL, BACK, BACK_TO_MENU}:
            await _show_home(api, message, state)
            return
        if message.text not in {OPERATIONS_TODAY, OPERATIONS_WEEK, OPERATIONS_MONTH, OPERATIONS_ALL}:
            await message.answer("Выбери период кнопкой.", reply_markup=operations_keyboard())
            return
        await _show_operations(api, message, state, period=message.text)

    @router.message(StateFilter(FinanceBotState.waiting_goal_title))
    async def handle_goal_title(message: Message, state: FSMContext) -> None:
        if not message.text:
            return
        if message.text in {CANCEL, BACK, BACK_TO_MENU}:
            await state.clear()
            await _show_goals_menu(api, message)
            return
        title = message.text.strip()
        if not title:
            await message.answer("Напиши название цели.", reply_markup=cancel_keyboard())
            return
        await state.update_data(goal_title=title)
        await state.set_state(FinanceBotState.waiting_goal_target)
        await message.answer("Какая сумма нужна?", reply_markup=temporary_keyboard([BACK, CANCEL], width=1))

    @router.message(StateFilter(FinanceBotState.waiting_goal_target))
    async def handle_goal_target(message: Message, state: FSMContext) -> None:
        if not message.text:
            return
        if message.text == BACK:
            await state.set_state(FinanceBotState.waiting_goal_title)
            await message.answer("Как назвать цель?", reply_markup=cancel_keyboard())
            return
        if message.text in {CANCEL, BACK_TO_MENU}:
            await state.clear()
            await _show_goals_menu(api, message)
            return

        amount = _parse_amount(message.text, allow_zero=False)
        if amount is None:
            await message.answer("Нужна сумма цифрами. Например: 150 000", reply_markup=temporary_keyboard([BACK, CANCEL], width=1))
            return

        await state.update_data(goal_target=amount)
        await state.set_state(FinanceBotState.waiting_goal_term)
        await message.answer(
            "Когда хочешь достичь цель?",
            reply_markup=goal_term_keyboard(),
        )

    @router.message(StateFilter(FinanceBotState.waiting_goal_term))
    async def handle_goal_term(message: Message, state: FSMContext) -> None:
        if not message.text:
            return
        if message.text == BACK:
            await state.set_state(FinanceBotState.waiting_goal_target)
            await message.answer("Какая сумма нужна?", reply_markup=temporary_keyboard([BACK, CANCEL], width=1))
            return
        if message.text in {CANCEL, BACK_TO_MENU}:
            await state.clear()
            await _show_goals_menu(api, message)
            return

        offset_map = {
            GOAL_TERM_1_MONTH: 30,
            GOAL_TERM_3_MONTHS: 90,
            GOAL_TERM_6_MONTHS: 180,
            GOAL_TERM_1_YEAR: 365,
        }
        if message.text == GOAL_TERM_CUSTOM_DATE:
            await state.set_state(FinanceBotState.waiting_goal_date)
            await message.answer(
                "Введи дату.\nНапример: 31.05.2027",
                reply_markup=temporary_keyboard([BACK, CANCEL], width=1),
            )
            return
        if message.text not in offset_map:
            await message.answer("Выбери срок кнопкой.", reply_markup=goal_term_keyboard())
            return

        target_date = date.today() + timedelta(days=offset_map[message.text])
        await _prepare_goal_saving_day(api, message, state, target_date=target_date)

    @router.message(StateFilter(FinanceBotState.waiting_goal_date))
    async def handle_goal_date(message: Message, state: FSMContext) -> None:
        if not message.text or not message.from_user:
            return
        if message.text == BACK:
            await state.set_state(FinanceBotState.waiting_goal_term)
            await message.answer("Когда хочешь достичь цель?", reply_markup=goal_term_keyboard())
            return
        if message.text in {CANCEL, BACK_TO_MENU}:
            await state.clear()
            await _show_goals_menu(api, message)
            return

        target_date = _parse_date(message.text)
        if target_date is None:
            await message.answer("Нужна дата.\nНапример: 31.05.2027", reply_markup=temporary_keyboard([BACK, CANCEL], width=1))
            return
        if target_date < date.today():
            await message.answer("❌ Дата уже прошла", reply_markup=temporary_keyboard([BACK, CANCEL], width=1))
            return
        await _prepare_goal_saving_day(api, message, state, target_date=target_date)

    @router.message(StateFilter(FinanceBotState.waiting_goal_saving_day_choice))
    async def handle_goal_saving_day_choice(message: Message, state: FSMContext) -> None:
        if not message.text:
            return
        data = await state.get_data()
        if message.text == BACK:
            await state.set_state(FinanceBotState.waiting_goal_term)
            await message.answer("Когда хочешь достичь цель?", reply_markup=goal_term_keyboard())
            return
        if message.text in {CANCEL, BACK_TO_MENU}:
            await state.clear()
            await _show_goals_menu(api, message)
            return
        if message.text == GOAL_SAME_DAY:
            saving_day = int(data.get("profile_goal_saving_day", 1))
            await state.update_data(goal_saving_day=saving_day)
            await _move_to_goal_plan(message, state)
            return
        if message.text == GOAL_NEW_DAY:
            await state.set_state(FinanceBotState.waiting_goal_saving_day_value)
            await message.answer("Введи день месяца.\nНапример: 10", reply_markup=temporary_keyboard([BACK, CANCEL], width=1))
            return
        await message.answer("Выбери вариант кнопкой.", reply_markup=goal_saving_day_keyboard())

    @router.message(StateFilter(FinanceBotState.waiting_goal_saving_day_value))
    async def handle_goal_saving_day_value(message: Message, state: FSMContext) -> None:
        if not message.text:
            return
        if message.text == BACK:
            data = await state.get_data()
            if data.get("profile_goal_saving_day"):
                await state.set_state(FinanceBotState.waiting_goal_saving_day_choice)
                await message.answer("Выбери день накопления.", reply_markup=goal_saving_day_keyboard())
                return
            await state.set_state(FinanceBotState.waiting_goal_term)
            await message.answer("Когда хочешь достичь цель?", reply_markup=goal_term_keyboard())
            return
        if message.text in {CANCEL, BACK_TO_MENU}:
            await state.clear()
            await _show_goals_menu(api, message)
            return

        saving_day = _parse_day(message.text)
        if saving_day is None:
            await message.answer("Нужен день месяца от 1 до 31.", reply_markup=temporary_keyboard([BACK, CANCEL], width=1))
            return

        await state.update_data(goal_saving_day=saving_day)
        await _move_to_goal_plan(message, state)

    @router.message(StateFilter(FinanceBotState.waiting_goal_plan))
    async def handle_goal_plan(message: Message, state: FSMContext) -> None:
        if not message.text:
            return
        if message.text == BACK:
            data = await state.get_data()
            if data.get("profile_goal_saving_day"):
                await state.set_state(FinanceBotState.waiting_goal_saving_day_choice)
                await message.answer("Выбери день накопления.", reply_markup=goal_saving_day_keyboard())
            else:
                await state.set_state(FinanceBotState.waiting_goal_saving_day_value)
                await message.answer("Введи день месяца.", reply_markup=temporary_keyboard([BACK, CANCEL], width=1))
            return
        if message.text in {CANCEL, BACK_TO_MENU}:
            await state.clear()
            await _show_goals_menu(api, message)
            return

        data = await state.get_data()
        options = dict(data.get("goal_plan_options", {}))
        choice = {
            GOAL_PLAN_EASY: "easy",
            GOAL_PLAN_MEDIUM: "medium",
            GOAL_PLAN_FAST: "fast",
        }.get(message.text)
        if message.text == GOAL_PLAN_MANUAL:
            await state.set_state(FinanceBotState.waiting_goal_manual_plan)
            await message.answer("Сколько откладывать в месяц?", reply_markup=temporary_keyboard([BACK, CANCEL], width=1))
            return
        if choice is None or choice not in options:
            await message.answer("Выбери вариант кнопкой.", reply_markup=goal_plan_keyboard())
            return
        await _create_goal_from_state(api, message, state, planned_monthly_amount=int(options[choice]))

    @router.message(StateFilter(FinanceBotState.waiting_goal_manual_plan))
    async def handle_goal_manual_plan(message: Message, state: FSMContext) -> None:
        if not message.text:
            return
        if message.text == BACK:
            data = await state.get_data()
            await state.set_state(FinanceBotState.waiting_goal_plan)
            await message.answer(
                _goal_plan_prompt(
                    int(data.get("goal_target", 0)),
                    date.fromisoformat(str(data.get("goal_target_date"))),
                    dict(data.get("goal_plan_options", {})),
                    int(data.get("goal_saving_day", 1)),
                ),
                reply_markup=goal_plan_keyboard(),
            )
            return
        if message.text in {CANCEL, BACK_TO_MENU}:
            await state.clear()
            await _show_goals_menu(api, message)
            return

        planned_amount = _parse_amount(message.text, allow_zero=False)
        if planned_amount is None:
            await message.answer("Нужна сумма цифрами. Например: 15 000", reply_markup=temporary_keyboard([BACK, CANCEL], width=1))
            return

        data = await state.get_data()
        target_amount = int(data.get("goal_target", 0))
        target_date = date.fromisoformat(str(data.get("goal_target_date")))
        months = _months_until(target_date)
        if planned_amount * months < target_amount:
            await message.answer(
                "⚠️ Ты не успеешь накопить\n\n"
                f"С такой суммой накопишь: {_format_money(planned_amount * months)}\n"
                f"К цели: {_format_money(target_amount)} до {_format_date(target_date)}",
                reply_markup=temporary_keyboard([BACK, CANCEL], width=1),
            )
            return

        await _create_goal_from_state(api, message, state, planned_monthly_amount=planned_amount)

    @router.message(StateFilter(FinanceBotState.waiting_goal_pick_for_topup))
    async def handle_goal_pick_for_topup(message: Message, state: FSMContext) -> None:
        if not message.text:
            return
        if message.text in {BACK, CANCEL, BACK_TO_MENU}:
            await state.clear()
            await _show_goals_menu(api, message)
            return
        goal_id = _parse_item_button(message.text)
        buttons = list((await state.get_data()).get("goal_buttons", []))
        if goal_id is None:
            await message.answer("Выбери цель кнопкой.", reply_markup=temporary_keyboard(buttons + [CANCEL], width=1))
            return
        await state.update_data(selected_goal_id=goal_id)
        await state.set_state(FinanceBotState.waiting_goal_topup_amount)
        await message.answer("На сколько пополняем цель?", reply_markup=retry_cancel_keyboard())

    @router.message(StateFilter(FinanceBotState.waiting_goal_topup_amount))
    async def handle_goal_topup_amount(message: Message, state: FSMContext) -> None:
        if not message.text or not message.from_user:
            return
        if message.text in {BACK, CANCEL, BACK_TO_MENU}:
            await state.clear()
            await _show_goals_menu(api, message)
            return
        if message.text == RETRY_AMOUNT:
            await message.answer("Введи другую сумму.", reply_markup=retry_cancel_keyboard())
            return

        amount = _parse_amount(message.text, allow_zero=False)
        if amount is None:
            await message.answer("Нужна сумма цифрами. Например: 5 000", reply_markup=retry_cancel_keyboard())
            return

        goal_id = int((await state.get_data()).get("selected_goal_id", 0))
        if goal_id <= 0:
            await _start_goal_topup_flow(api, message, state)
            return

        try:
            result = await api.contribute_to_goal(
                message.from_user.id,
                goal_id=goal_id,
                amount=amount,
                deduct_from_balance=False,
            )
        except BotApiError as error:
            await _show_api_error(message, error, reply_markup=retry_cancel_keyboard())
            return

        await state.clear()
        await message.answer(_format_goal_contribution(result, amount), reply_markup=goals_keyboard())

    @router.message(StateFilter(FinanceBotState.waiting_goal_manage_pick))
    async def handle_goal_manage_pick(message: Message, state: FSMContext) -> None:
        if not message.text:
            return
        data = await state.get_data()
        origin = str(data.get("goal_manage_origin", "goals"))
        if message.text in {BACK, CANCEL, BACK_TO_MENU}:
            if origin == "settings":
                await _show_settings(api, message, state)
                return
            await state.clear()
            await _show_goals_menu(api, message)
            return
        goal_id = _parse_item_button(message.text)
        buttons = list(data.get("goal_buttons", []))
        if goal_id is None:
            await message.answer("Выбери цель кнопкой.", reply_markup=temporary_keyboard(buttons + [BACK], width=1))
            return
        await state.update_data(selected_goal_manage_id=goal_id)
        await state.set_state(FinanceBotState.waiting_goal_manage_action)
        await _show_selected_goal_menu(api, message, state, goal_id)

    @router.message(StateFilter(FinanceBotState.waiting_goal_manage_action))
    async def handle_goal_manage_action(message: Message, state: FSMContext) -> None:
        if not message.text:
            return
        if message.text == BACK:
            origin = str((await state.get_data()).get("goal_manage_origin", "goals"))
            await _start_goal_management(api, message, state, origin=origin)
            return
        if message.text in {CANCEL, BACK_TO_MENU}:
            await state.clear()
            await _show_goals_menu(api, message)
            return

        mapping = {
            GOAL_EDIT_TITLE: FinanceBotState.waiting_goal_edit_title,
            GOAL_EDIT_TARGET: FinanceBotState.waiting_goal_edit_target,
            GOAL_EDIT_DATE: FinanceBotState.waiting_goal_edit_date,
            GOAL_DELETE: FinanceBotState.waiting_goal_delete_confirm,
        }
        next_state = mapping.get(message.text)
        if next_state is None:
            await message.answer("Выбери действие кнопкой.", reply_markup=goal_actions_keyboard())
            return
        await state.set_state(next_state)
        if message.text == GOAL_EDIT_TITLE:
            prompt = "Новое название цели:"
            markup = temporary_keyboard([BACK, CANCEL], width=1)
        elif message.text == GOAL_EDIT_TARGET:
            prompt = "Новая сумма цели:"
            markup = temporary_keyboard([BACK, CANCEL], width=1)
        elif message.text == GOAL_EDIT_DATE:
            prompt = "Новый срок.\nНапример: 31.05.2027"
            markup = temporary_keyboard([BACK, CANCEL], width=1)
        else:
            prompt = "Удалить цель?"
            markup = yes_no_keyboard()
        await message.answer(prompt, reply_markup=markup)

    @router.message(StateFilter(FinanceBotState.waiting_goal_edit_title))
    async def handle_goal_edit_title(message: Message, state: FSMContext) -> None:
        await _handle_goal_patch(api, message, state, field="title")

    @router.message(StateFilter(FinanceBotState.waiting_goal_edit_target))
    async def handle_goal_edit_target(message: Message, state: FSMContext) -> None:
        await _handle_goal_patch(api, message, state, field="target")

    @router.message(StateFilter(FinanceBotState.waiting_goal_edit_date))
    async def handle_goal_edit_date(message: Message, state: FSMContext) -> None:
        await _handle_goal_patch(api, message, state, field="date")

    @router.message(StateFilter(FinanceBotState.waiting_goal_delete_confirm))
    async def handle_goal_delete_confirm(message: Message, state: FSMContext) -> None:
        if not message.text or not message.from_user:
            return
        if message.text in {BACK, CANCEL, BACK_TO_MENU, NO}:
            goal_id = int((await state.get_data()).get("selected_goal_manage_id", 0))
            await state.set_state(FinanceBotState.waiting_goal_manage_action)
            await _show_selected_goal_menu(api, message, state, goal_id)
            return
        if message.text != YES:
            await message.answer("Подтверди кнопкой.", reply_markup=yes_no_keyboard())
            return

        goal_id = int((await state.get_data()).get("selected_goal_manage_id", 0))
        try:
            result = await api.delete_goal(message.from_user.id, goal_id)
        except BotApiError as error:
            await _show_api_error(message, error, reply_markup=goal_actions_keyboard())
            return

        origin = str((await state.get_data()).get("goal_manage_origin", "goals"))
        await state.clear()
        reply_markup = await _settings_reply_markup(api, message.from_user.id) if origin == "settings" else goals_keyboard()
        await message.answer(result["message"], reply_markup=reply_markup)

    @router.message(StateFilter(FinanceBotState.waiting_balance_value))
    async def handle_balance_value(message: Message, state: FSMContext) -> None:
        if not message.text or not message.from_user:
            return
        if message.text in {BACK, CANCEL, BACK_TO_MENU}:
            await _show_settings(api, message, state)
            return

        amount = _parse_amount(message.text, allow_zero=True)
        if amount is None:
            await message.answer("Нужна сумма цифрами. Например: 64 000", reply_markup=temporary_keyboard([BACK, CANCEL], width=1))
            return

        try:
            profile = await api.update_profile(message.from_user.id, current_balance=amount)
        except BotApiError as error:
            await _show_api_error(message, error, reply_markup=await _settings_reply_markup(api, message.from_user.id))
            return

        await state.clear()
        await message.answer(
            "✅ Баланс обновлён\n"
            f"💰 Баланс: {_format_money(profile['current_balance'])}",
            reply_markup=await _settings_reply_markup(api, message.from_user.id),
        )

    @router.message(StateFilter(FinanceBotState.waiting_last_edit_field))
    async def handle_last_edit_field(message: Message, state: FSMContext) -> None:
        if not message.text:
            return
        origin = str((await state.get_data()).get("last_edit_origin", "menu"))
        if message.text == CANCEL:
            await _return_from_last_edit(api, message, state, origin)
            return
        if message.text == EDIT_TITLE:
            await state.set_state(FinanceBotState.waiting_last_edit_title)
            await message.answer(
                "Введи новое название.\n\nПример:\nеда торт",
                reply_markup=temporary_keyboard([BACK, CANCEL], width=1),
            )
            return
        if message.text == EDIT_AMOUNT:
            await state.set_state(FinanceBotState.waiting_last_edit_amount)
            await message.answer(
                "Введи новую сумму.",
                reply_markup=temporary_keyboard([BACK, CANCEL], width=1),
            )
            return
        if message.text == EDIT_CATEGORY:
            await state.set_state(FinanceBotState.waiting_last_edit_category)
            await message.answer(
                "Введи новую категорию.",
                reply_markup=temporary_keyboard(DEFAULT_CATEGORY_CHOICES + [BACK, CANCEL], width=1),
            )
            return
        await message.answer("Выбери действие кнопкой.", reply_markup=edit_last_keyboard())

    @router.message(StateFilter(FinanceBotState.waiting_last_edit_amount))
    async def handle_last_edit_amount(message: Message, state: FSMContext) -> None:
        await _handle_last_edit(api, message, state, field="amount")

    @router.message(StateFilter(FinanceBotState.waiting_last_edit_title))
    async def handle_last_edit_title(message: Message, state: FSMContext) -> None:
        await _handle_last_edit(api, message, state, field="title")

    @router.message(StateFilter(FinanceBotState.waiting_last_edit_category))
    async def handle_last_edit_category(message: Message, state: FSMContext) -> None:
        await _handle_last_edit(api, message, state, field="category")

    @router.message(StateFilter(FinanceBotState.waiting_backend_followup))
    async def handle_backend_followup(message: Message, state: FSMContext) -> None:
        if not message.text:
            return
        if message.text in {BACK, CANCEL, BACK_TO_MENU}:
            await _show_home(api, message, state)
            return

        payload = await _request_backend_payload(api=api, message=message, text=message.text)
        if payload is None:
            return

        if _needs_mandatory_expense_flow(payload):
            await _start_mandatory_add_flow(api, message, state, origin="onboarding")
            return

        await _present_backend_response(api, message, payload)
        await _continue_backend_queue_if_ready(api, message, state, payload)

    @router.message(F.text == BACK_TO_MENU)
    async def back_to_menu_entry(message: Message, state: FSMContext) -> None:
        await _show_home(api, message, state)

    @router.message(F.text == CANCEL)
    async def cancel_entry(message: Message, state: FSMContext) -> None:
        await _show_home(api, message, state)

    @router.message()
    async def handle_any_text(message: Message, state: FSMContext) -> None:
        if not message.text:
            return
        await _process_backend_lines(
            api=api,
            message=message,
            state=state,
            raw_text=message.text,
        )

    return router


async def _send_backend_message(
    *,
    api: FinanceApiClient,
    message: Message,
    state: FSMContext,
    text: str,
) -> None:
    if not message.from_user:
        return

    payload = await _request_backend_payload(api=api, message=message, text=text)
    if payload is None:
        return

    if _needs_mandatory_expense_flow(payload):
        await _start_mandatory_add_flow(api, message, state, origin="onboarding")
        return

    await _present_backend_response(api, message, payload)


async def _request_backend_payload(
    *,
    api: FinanceApiClient,
    message: Message,
    text: str,
    force_category_review: bool = False,
) -> dict | None:
    if not message.from_user:
        return None

    try:
        return await api.send_chat_message(
            message.from_user.id,
            text,
            force_category_review=force_category_review,
        )
    except BotApiError as error:
        await _show_api_error(message, error)
        return None


async def _process_backend_lines(
    *,
    api: FinanceApiClient,
    message: Message,
    state: FSMContext,
    raw_text: str,
    transform=None,
) -> None:
    lines = split_message_lines(raw_text)
    if not lines:
        return

    prepared_lines = [transform(line) if transform is not None else line for line in lines]
    await _drain_backend_queue(
        api=api,
        message=message,
        state=state,
        lines=prepared_lines,
    )


async def _drain_backend_queue(
    *,
    api: FinanceApiClient,
    message: Message,
    state: FSMContext,
    lines: list[str],
    force_category_review: bool = False,
) -> None:
    remaining = list(lines)
    while remaining:
        text = remaining.pop(0)
        payload = await _request_backend_payload(
            api=api,
            message=message,
            text=text,
            force_category_review=force_category_review,
        )
        if payload is None:
            return

        if _needs_mandatory_expense_flow(payload):
            await _start_mandatory_add_flow(api, message, state, origin="onboarding")
            return

        await _present_backend_response(api, message, payload)

        if await _backend_requires_followup(api, message, payload):
            await state.set_state(FinanceBotState.waiting_backend_followup)
            await state.update_data(
                backend_queue=remaining,
                backend_force_category_review=True,
            )
            return

    if await state.get_state() == FinanceBotState.waiting_backend_followup.state:
        await state.clear()


async def _continue_backend_queue_if_ready(
    api: FinanceApiClient,
    message: Message,
    state: FSMContext,
    payload: dict,
) -> None:
    if await _backend_requires_followup(api, message, payload):
        await state.set_state(FinanceBotState.waiting_backend_followup)
        return

    data = await state.get_data()
    remaining = list(data.get("backend_queue", []))
    force_category_review = bool(data.get("backend_force_category_review"))
    if not remaining:
        await state.clear()
        return

    await _drain_backend_queue(
        api=api,
        message=message,
        state=state,
        lines=remaining,
        force_category_review=force_category_review,
    )


async def _backend_requires_followup(
    api: FinanceApiClient,
    message: Message,
    payload: dict,
) -> bool:
    if payload.get("buttons"):
        return True
    if not message.from_user:
        return False

    profile = await _get_profile(api, message.from_user.id)
    if profile is None:
        return False

    if profile.get("pending_action"):
        return True
    if not profile.get("onboarding_completed") and profile.get("onboarding_step"):
        return True
    return False


async def _present_backend_response(
    api: FinanceApiClient,
    message: Message,
    payload: dict,
) -> None:
    if not message.from_user:
        return

    profile = await _get_profile(api, message.from_user.id)
    if profile is None:
        await message.answer(payload["reply_text"], reply_markup=remove_keyboard())
        return

    if payload.get("buttons"):
        await message.answer(
            payload["reply_text"],
            reply_markup=_keyboard_for_backend_buttons(list(payload["buttons"])),
        )
        return

    if profile.get("onboarding_completed"):
        await message.answer(
            payload["reply_text"],
            reply_markup=main_menu_keyboard(profile["mode"]),
        )
        return

    await message.answer(payload["reply_text"], reply_markup=remove_keyboard())


async def _show_home(api: FinanceApiClient, message: Message, state: FSMContext) -> None:
    await state.clear()
    if not message.from_user:
        return

    profile = await _get_profile(api, message.from_user.id)
    if profile is None:
        await message.answer("Не удалось получить профиль.", reply_markup=remove_keyboard())
        return

    if not profile.get("onboarding_completed"):
        await _send_backend_message(api=api, message=message, state=state, text="/start")
        return

    await _send_backend_message(api=api, message=message, state=state, text="баланс")


async def _show_settings(api: FinanceApiClient, message: Message, state: FSMContext) -> None:
    await state.clear()
    if not message.from_user:
        return
    await message.answer("⚙️ Настройки", reply_markup=await _settings_reply_markup(api, message.from_user.id))


async def _show_total(api: FinanceApiClient, message: Message, state: FSMContext) -> None:
    await state.clear()
    if not message.from_user:
        return

    profile = await _get_profile(api, message.from_user.id)
    if profile is None:
        await message.answer("Не удалось получить итог.", reply_markup=remove_keyboard())
        return

    await message.answer(
        "🧾 Итог\n"
        f"💰 Осталось: {_format_money(int(profile['current_balance']))}",
        reply_markup=main_menu_keyboard(profile["mode"]),
    )


async def _start_mode_flow(api: FinanceApiClient, message: Message, state: FSMContext, *, origin: str) -> None:
    await state.set_state(FinanceBotState.waiting_mode)
    await state.update_data(mode_origin=origin)
    await message.answer(
        "Выбери режим.\n\n"
        "🟢 Простой:\n"
        "— запись доходов и расходов\n"
        "— показ баланса\n\n"
        "🔵 Умный:\n"
        "— safe-to-spend\n"
        "— цели\n"
        "— обязательные расходы\n"
        "— аналитика",
        reply_markup=mode_keyboard(),
    )


async def _return_from_mode(api: FinanceApiClient, message: Message, state: FSMContext, origin: str) -> None:
    if origin == "settings":
        await _show_settings(api, message, state)
        return
    await _show_home(api, message, state)


async def _ensure_smart_mode(
    api: FinanceApiClient,
    message: Message,
    *,
    from_settings: bool = False,
) -> bool:
    if not message.from_user:
        return False
    profile = await _get_profile(api, message.from_user.id)
    if profile is None:
        await message.answer("Не удалось получить профиль.")
        return False
    if profile["mode"] == "smart":
        return True

    reply_markup = await _settings_reply_markup(api, message.from_user.id) if from_settings else main_menu_keyboard(profile["mode"])
    await message.answer(
        "Эта функция доступна в умном режиме.\nПереключить можно в Настройки → Режим.",
        reply_markup=reply_markup,
    )
    return False


async def _show_statistics(api: FinanceApiClient, message: Message) -> None:
    if not message.from_user:
        return
    try:
        stats = await api.get_stats(message.from_user.id)
        transactions = await api.get_transactions(message.from_user.id)
        goals = await api.get_goals(message.from_user.id)
        mandatory = await api.get_mandatory_expenses(message.from_user.id)
    except BotApiError as error:
        await _show_api_error(message, error)
        return

    lines = [
        "📊 Статистика",
        f"💰 Баланс: {_format_money(stats['current_balance'])}",
        f"💸 Можно тратить: {_format_money(stats['safe_to_spend'])}",
        f"📈 Доходы всего: +{_format_money(stats['total_income'])}",
        f"📉 Расходы всего: -{_format_money(stats['total_expense'])}",
        f"📌 Обязательные расходы: {_format_money(stats['mandatory_expenses_amount'])}",
        f"🎯 Цели в работе: {stats['active_goals_count']}",
    ]
    if stats["expense_by_category"]:
        lines.append("Топ категорий:")
        for item in stats["expense_by_category"][:3]:
            lines.append(f"• {item['category']} — {_format_money(item['total_amount'])}")
        top_item = stats["expense_by_category"][0]
        if stats["total_expense"] > 0:
            share = round((top_item["total_amount"] / stats["total_expense"]) * 100)
            lines.append(f"Ты потратил {share}% на {top_item['category'].lower()} 😳")

    insights = _build_smart_insights(
        stats=stats,
        transactions=transactions.get("items", []),
        goals=goals.get("items", []),
        mandatory=mandatory.get("items", []),
    )
    if insights:
        lines.append("")
        lines.extend(insights)
    await message.answer("\n".join(lines), reply_markup=main_menu_keyboard("smart"))


async def _show_operations(
    api: FinanceApiClient,
    message: Message,
    state: FSMContext,
    *,
    period: str,
) -> None:
    if not message.from_user:
        return
    try:
        summary = await api.get_transactions(message.from_user.id)
    except BotApiError as error:
        await _show_api_error(message, error)
        return

    items = _filter_transactions(summary.get("items", []), period)
    await state.set_state(FinanceBotState.waiting_operations_period)
    lines = [f"📜 Операции: {_period_title(period)}"]
    if not items:
        lines.append("За этот период операций нет.")
    else:
        for item in items[:20]:
            lines.append(_format_transaction_line(item))
    await message.answer("\n".join(lines), reply_markup=operations_keyboard())


async def _show_goals_menu(api: FinanceApiClient, message: Message) -> None:
    if not message.from_user:
        return
    try:
        goals = await api.get_goals(message.from_user.id)
    except BotApiError as error:
        await _show_api_error(message, error)
        return

    lines = ["🎯 Цели"]
    if goals["items"]:
        lines.append(f"Сохранено: {_format_money(goals['total_saved_amount'])} из {_format_money(goals['total_target_amount'])}")
        for goal in goals["items"][:5]:
            line = (
                f"• {goal['title']} — {_format_money(goal['current_amount'])} / "
                f"{_format_money(goal['target_amount'])} ({goal['progress_percent']}%)"
            )
            if goal.get("target_date"):
                line += f"\n  до {_format_date(goal['target_date'])}"
            if goal.get("planned_monthly_amount"):
                line += f"\n  план: {_format_money(goal['planned_monthly_amount'])} в месяц"
            lines.append(line)
    else:
        lines.append("Пока целей нет.")
    await message.answer("\n".join(lines), reply_markup=goals_keyboard())


async def _show_mandatory_overview(
    api: FinanceApiClient,
    message: Message,
    state: FSMContext,
    *,
    prefix: str = "",
) -> None:
    await state.clear()
    if not message.from_user:
        return
    try:
        summary = await api.get_mandatory_expenses(message.from_user.id)
    except BotApiError as error:
        await _show_api_error(message, error)
        return

    lines = ["📉 Обязательные расходы"]
    if summary["items"]:
        lines.append("")
        for item in summary["items"]:
            lines.append(
                f"{item['title']} — {_format_money(item['monthly_amount'])} ({item['billing_day']} число)"
            )
        lines.append("")
        lines.append(f"Итого: {_format_money(summary['total_monthly_amount'])}")
    else:
        lines.append("Пока ничего не добавлено.")

    await message.answer(
        prefix + "\n".join(lines),
        reply_markup=mandatory_keyboard(bool(summary["items"])),
    )


async def _start_mandatory_add_flow(
    api: FinanceApiClient,
    message: Message,
    state: FSMContext,
    *,
    origin: str = "menu",
) -> None:
    if not message.from_user:
        return
    await state.set_state(FinanceBotState.waiting_mandatory_entry)
    await state.update_data(mandatory_origin=origin, mandatory_started=False)
    await message.answer(
        "Добавь обязательные расходы:\n\n"
        "Формат:\n"
        "название сумма день\n\n"
        "Примеры:\n"
        "квартира 12000 5\n"
        "телефон 500 10\n\n"
        "где день — это число месяца, когда нужно оплатить "
        "(например, 5 число каждого месяца)\n\n"
        "Когда закончишь — нажми «Готово»",
        reply_markup=done_cancel_keyboard(),
    )


async def _cancel_mandatory_add(
    api: FinanceApiClient,
    message: Message,
    state: FSMContext,
    origin: str,
) -> None:
    if origin == "onboarding":
        await _finish_mandatory_flow(api, message, state, total_override=0)
        return
    await _show_mandatory_overview(api, message, state)


async def _finish_mandatory_flow(
    api: FinanceApiClient,
    message: Message,
    state: FSMContext,
    *,
    total_override: int | None = None,
) -> None:
    if not message.from_user:
        return
    data = await state.get_data()
    origin = str(data.get("mandatory_origin", "menu"))

    if total_override is None:
        summary = await api.get_mandatory_expenses(message.from_user.id)
    else:
        summary = {
            "items": [],
            "total_monthly_amount": total_override,
        }
    total = int(summary["total_monthly_amount"])

    await state.clear()
    await message.answer(
        _format_mandatory_finish(summary),
        reply_markup=remove_keyboard() if origin == "onboarding" else mandatory_keyboard(bool(summary["items"])),
    )
    if origin == "onboarding":
        await _send_backend_message(api=api, message=message, state=state, text=str(total))
        return
    return


async def _start_mandatory_manage_flow(api: FinanceApiClient, message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    try:
        summary = await api.get_mandatory_expenses(message.from_user.id)
    except BotApiError as error:
        await _show_api_error(message, error)
        return
    if not summary["items"]:
        await _show_mandatory_overview(api, message, state)
        return

    buttons = [f"{item['id']}. {item['title']}" for item in summary["items"]]
    await state.set_state(FinanceBotState.waiting_mandatory_manage_pick)
    await state.update_data(mandatory_buttons=buttons)
    await message.answer("Какой расход изменить?", reply_markup=temporary_keyboard(buttons + [BACK], width=1))


async def _show_selected_mandatory(
    api: FinanceApiClient,
    message: Message,
    state: FSMContext,
    expense_id: int,
) -> None:
    if not message.from_user:
        return
    summary = await api.get_mandatory_expenses(message.from_user.id)
    item = next((entry for entry in summary["items"] if entry["id"] == expense_id), None)
    if item is None:
        await _show_mandatory_overview(api, message, state)
        return
    await state.update_data(selected_mandatory_id=expense_id)
    text = (
        f"{item['title']}\n"
        f"Сумма: {_format_money(item['monthly_amount'])}\n"
        f"День списания: {item['billing_day']} число"
    )
    await message.answer(text, reply_markup=mandatory_actions_keyboard())


async def _handle_mandatory_patch(
    api: FinanceApiClient,
    message: Message,
    state: FSMContext,
    *,
    field: str,
) -> None:
    if not message.text or not message.from_user:
        return
    if message.text in {BACK, CANCEL, BACK_TO_MENU}:
        expense_id = int((await state.get_data()).get("selected_mandatory_id", 0))
        await state.set_state(FinanceBotState.waiting_mandatory_manage_action)
        await _show_selected_mandatory(api, message, state, expense_id)
        return

    expense_id = int((await state.get_data()).get("selected_mandatory_id", 0))
    payload: dict[str, object]
    if field == "title":
        payload = {"title": message.text.strip()}
    elif field == "amount":
        amount = _parse_amount(message.text, allow_zero=False)
        if amount is None:
            await message.answer("Нужна сумма цифрами.", reply_markup=temporary_keyboard([BACK, CANCEL], width=1))
            return
        payload = {"monthly_amount": amount}
    else:
        billing_day = _parse_day(message.text)
        if billing_day is None:
            await message.answer("Нужен день месяца от 1 до 31.", reply_markup=temporary_keyboard([BACK, CANCEL], width=1))
            return
        payload = {"billing_day": billing_day}

    try:
        await api.update_mandatory_expense(message.from_user.id, expense_id, **payload)
    except BotApiError as error:
        await _show_api_error(message, error, reply_markup=mandatory_actions_keyboard())
        return

    await state.set_state(FinanceBotState.waiting_mandatory_manage_action)
    await _show_selected_mandatory(api, message, state, expense_id)


async def _prepare_goal_saving_day(
    api: FinanceApiClient,
    message: Message,
    state: FSMContext,
    *,
    target_date: date,
) -> None:
    if not message.from_user:
        return
    profile = await _get_profile(api, message.from_user.id)
    if profile is None:
        await message.answer("Не удалось получить профиль.", reply_markup=main_menu_keyboard())
        return

    await state.update_data(
        goal_target_date=target_date.isoformat(),
        profile_goal_saving_day=profile.get("goal_saving_day"),
    )
    if profile.get("goal_saving_day"):
        await state.set_state(FinanceBotState.waiting_goal_saving_day_choice)
        await message.answer(
            f"В какой день откладывать?\nСейчас: {profile['goal_saving_day']} число",
            reply_markup=goal_saving_day_keyboard(),
        )
        return

    await state.set_state(FinanceBotState.waiting_goal_saving_day_value)
    await message.answer(
        "В какой день откладывать?\nНапример: 10",
        reply_markup=temporary_keyboard([BACK, CANCEL], width=1),
    )


async def _move_to_goal_plan(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    target_amount = int(data.get("goal_target", 0))
    target_date = date.fromisoformat(str(data.get("goal_target_date")))
    saving_day = int(data.get("goal_saving_day", 1))
    plan_options = _build_goal_plan_options(target_amount, target_date)
    await state.update_data(goal_plan_options=plan_options)
    await state.set_state(FinanceBotState.waiting_goal_plan)
    await message.answer(
        _goal_plan_prompt(target_amount, target_date, plan_options, saving_day),
        reply_markup=goal_plan_keyboard(),
    )


async def _create_goal_from_state(
    api: FinanceApiClient,
    message: Message,
    state: FSMContext,
    *,
    planned_monthly_amount: int,
) -> None:
    if not message.from_user:
        return
    data = await state.get_data()
    title = str(data.get("goal_title", "")).strip()
    target_amount = int(data.get("goal_target", 0))
    target_date = str(data.get("goal_target_date", ""))
    saving_day = int(data.get("goal_saving_day", 1))
    if not title or target_amount <= 0 or not target_date:
        await state.clear()
        await message.answer("Не получилось собрать данные цели. Давай ещё раз.", reply_markup=goals_keyboard())
        return

    try:
        await api.update_profile(message.from_user.id, goal_saving_day=saving_day)
        goal = await api.create_goal(
            message.from_user.id,
            title=title,
            target_amount=target_amount,
            target_date=target_date,
            planned_monthly_amount=planned_monthly_amount,
            saving_day=saving_day,
        )
    except BotApiError as error:
        await _show_api_error(message, error, reply_markup=goals_keyboard())
        return

    await state.clear()
    await message.answer(_format_goal_created(goal), reply_markup=goals_keyboard())


async def _start_goal_topup_flow(api: FinanceApiClient, message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    try:
        goals = await api.get_goals(message.from_user.id)
    except BotApiError as error:
        await _show_api_error(message, error)
        return
    if not goals["items"]:
        await state.clear()
        await message.answer("Сначала создай цель.", reply_markup=goals_keyboard())
        return

    buttons = [f"{item['id']}. {item['title']}" for item in goals["items"]]
    await state.set_state(FinanceBotState.waiting_goal_pick_for_topup)
    await state.update_data(goal_buttons=buttons)
    await message.answer("Какую цель пополняем?", reply_markup=temporary_keyboard(buttons + [CANCEL], width=1))


async def _start_goal_management(
    api: FinanceApiClient,
    message: Message,
    state: FSMContext,
    *,
    origin: str,
) -> None:
    if not message.from_user:
        return
    try:
        goals = await api.get_goals(message.from_user.id)
    except BotApiError as error:
        await _show_api_error(message, error)
        return
    if not goals["items"]:
        reply_markup = await _settings_reply_markup(api, message.from_user.id) if origin == "settings" else goals_keyboard()
        await state.clear()
        await message.answer("Пока целей нет.", reply_markup=reply_markup)
        return

    buttons = [f"{item['id']}. {item['title']}" for item in goals["items"]]
    await state.set_state(FinanceBotState.waiting_goal_manage_pick)
    await state.update_data(goal_manage_origin=origin, goal_buttons=buttons)
    await message.answer("Какую цель изменить?", reply_markup=temporary_keyboard(buttons + [BACK], width=1))


async def _show_selected_goal_menu(
    api: FinanceApiClient,
    message: Message,
    state: FSMContext,
    goal_id: int,
) -> None:
    if not message.from_user:
        return
    goals = await api.get_goals(message.from_user.id)
    goal = next((item for item in goals["items"] if item["id"] == goal_id), None)
    if goal is None:
        origin = str((await state.get_data()).get("goal_manage_origin", "goals"))
        await _start_goal_management(api, message, state, origin=origin)
        return
    await state.update_data(selected_goal_manage_id=goal_id)
    await message.answer(_format_goal_management_card(goal), reply_markup=goal_actions_keyboard())


async def _handle_goal_patch(
    api: FinanceApiClient,
    message: Message,
    state: FSMContext,
    *,
    field: str,
) -> None:
    if not message.text or not message.from_user:
        return
    if message.text in {BACK, CANCEL, BACK_TO_MENU}:
        goal_id = int((await state.get_data()).get("selected_goal_manage_id", 0))
        await state.set_state(FinanceBotState.waiting_goal_manage_action)
        await _show_selected_goal_menu(api, message, state, goal_id)
        return

    goal_id = int((await state.get_data()).get("selected_goal_manage_id", 0))
    payload: dict[str, object]
    if field == "title":
        payload = {"title": message.text.strip()}
    elif field == "target":
        amount = _parse_amount(message.text, allow_zero=False)
        if amount is None:
            await message.answer("Нужна сумма цифрами.", reply_markup=temporary_keyboard([BACK, CANCEL], width=1))
            return
        payload = {"target_amount": amount}
    else:
        target_date = _parse_date(message.text)
        if target_date is None or target_date < date.today():
            await message.answer("Нужна дата в будущем.\nНапример: 31.05.2027", reply_markup=temporary_keyboard([BACK, CANCEL], width=1))
            return
        payload = {"target_date": target_date.isoformat()}

    try:
        await api.update_goal(message.from_user.id, goal_id=goal_id, **payload)
    except BotApiError as error:
        await _show_api_error(message, error, reply_markup=goal_actions_keyboard())
        return

    await state.set_state(FinanceBotState.waiting_goal_manage_action)
    await _show_selected_goal_menu(api, message, state, goal_id)


async def _show_edit_last(
    api: FinanceApiClient,
    message: Message,
    state: FSMContext,
    *,
    origin: str,
) -> None:
    if not message.from_user:
        return
    try:
        summary = await api.get_transactions(message.from_user.id)
    except BotApiError as error:
        await _show_api_error(message, error)
        return
    items = summary.get("items", [])
    if not items:
        await state.clear()
        await message.answer(
            "Пока нет операций для редактирования.",
            reply_markup=await _origin_reply_markup(api, message.from_user.id, origin),
        )
        return

    await state.set_state(FinanceBotState.waiting_last_edit_field)
    await state.update_data(last_edit_origin=origin)
    await message.answer(
        "Последняя операция:\n"
        f"{_format_transaction_line(items[0])}\n\n"
        "Что изменить?",
        reply_markup=edit_last_keyboard(),
    )


async def _handle_last_edit(
    api: FinanceApiClient,
    message: Message,
    state: FSMContext,
    *,
    field: str,
) -> None:
    if not message.text or not message.from_user:
        return
    origin = str((await state.get_data()).get("last_edit_origin", "menu"))
    if message.text in {BACK, CANCEL, BACK_TO_MENU}:
        if field == "amount" or field == "title" or field == "category":
            await _show_edit_last(api, message, state, origin=origin)
        else:
            await _return_from_last_edit(api, message, state, origin)
        return

    payload: dict[str, object]
    if field == "amount":
        amount = _parse_amount(message.text, allow_zero=False)
        if amount is None:
            await message.answer("Нужна сумма цифрами. Например: 900", reply_markup=temporary_keyboard([BACK, CANCEL], width=1))
            return
        payload = {"amount": amount}
    elif field == "category":
        payload = {"category": message.text.strip().capitalize()}
    else:
        category, note = _parse_title_input(message.text)
        if not category:
            await message.answer("Напиши название ещё раз.\nНапример: еда торт", reply_markup=temporary_keyboard([BACK, CANCEL], width=1))
            return
        payload = {"category": category, "note": note}

    try:
        result = await api.update_last_transaction(message.from_user.id, **payload)
    except BotApiError as error:
        await _show_api_error(message, error, reply_markup=edit_last_keyboard())
        return

    await state.clear()
    await message.answer(
        _format_last_edit_result(result),
        reply_markup=await _origin_reply_markup(api, message.from_user.id, origin),
    )


async def _return_from_last_edit(
    api: FinanceApiClient,
    message: Message,
    state: FSMContext,
    origin: str,
) -> None:
    if origin == "settings":
        await _show_settings(api, message, state)
        return
    await _show_home(api, message, state)


async def _handle_reset_all(api: FinanceApiClient, message: Message, state: FSMContext) -> None:
    await state.clear()
    if not message.from_user:
        return
    try:
        result = await api.reset_all(message.from_user.id)
    except BotApiError as error:
        await _show_api_error(message, error)
        return
    await message.answer(result["message"], reply_markup=remove_keyboard())
    await _send_backend_message(api=api, message=message, state=state, text="/start")


async def _get_profile(api: FinanceApiClient, telegram_user_id: int) -> dict | None:
    try:
        return await api.get_profile(telegram_user_id)
    except BotApiError:
        return None


async def _settings_reply_markup(api: FinanceApiClient, telegram_user_id: int) -> ReplyKeyboardMarkup:
    profile = await _get_profile(api, telegram_user_id)
    return settings_keyboard(profile["mode"] if profile else "smart")


async def _origin_reply_markup(api: FinanceApiClient, telegram_user_id: int, origin: str):
    if origin == "settings":
        return await _settings_reply_markup(api, telegram_user_id)
    profile = await _get_profile(api, telegram_user_id)
    return main_menu_keyboard(profile["mode"] if profile else "smart")


def _coerce_expense_text(text: str) -> str:
    normalized = text.strip()
    if not normalized:
        return normalized
    if normalized.startswith("-"):
        return normalized
    if normalized.startswith("+"):
        return normalized[1:]
    if normalized.replace(" ", "").replace(",", "").replace(".", "").isdigit():
        return f"-{normalized}"
    return normalized


def _coerce_income_text(text: str) -> str:
    normalized = text.strip()
    if not normalized:
        return normalized
    if normalized.startswith("+"):
        return normalized
    if normalized.startswith("-"):
        return f"+{normalized[1:]}"
    if normalized[0].isdigit():
        return f"+{normalized}"
    return normalized


def _needs_mandatory_expense_flow(payload: dict) -> bool:
    return "добавь обязательные расходы" in _normalize(payload.get("reply_text", ""))


def _parse_amount(text: str, *, allow_zero: bool) -> int | None:
    cleaned = text.strip().replace("₽", "").replace(" ", "").replace(",", ".")
    if cleaned.startswith("+"):
        cleaned = cleaned[1:]
    if not cleaned:
        return None
    if cleaned.count(".") > 1:
        return None
    try:
        value = float(cleaned)
    except ValueError:
        return None
    normalized = int(round(value))
    if normalized < 0:
        return None
    if normalized == 0 and not allow_zero:
        return None
    return normalized


def _parse_named_amount_day(text: str) -> tuple[str, int, int] | None:
    cleaned = " ".join(text.strip().split())
    if not cleaned:
        return None
    parts = cleaned.rsplit(" ", 2)
    if len(parts) != 3:
        return None
    title = parts[0].strip()
    amount = _parse_amount(parts[1], allow_zero=False)
    billing_day = _parse_day(parts[2])
    if not title or amount is None or billing_day is None:
        return None
    return title, amount, billing_day


def _parse_day(text: str) -> int | None:
    stripped = text.strip()
    if not stripped.isdigit():
        return None
    value = int(stripped)
    if value < 1 or value > 31:
        return None
    return value


def _parse_date(text: str) -> date | None:
    raw = text.strip()
    if not raw:
        return None
    for fmt in ("%d.%m.%Y", "%d.%m.%y", "%Y-%m-%d"):
        try:
            return datetime.strptime(raw, fmt).date()
        except ValueError:
            continue
    return None


def _parse_title_input(text: str) -> tuple[str, str | None]:
    cleaned = text.replace("→", " ").strip()
    if not cleaned:
        return "", None
    parts = cleaned.split()
    category = parts[0].capitalize()
    note = " ".join(parts[1:]).strip() or None
    return category, note


def _parse_item_button(text: str) -> int | None:
    stripped = text.strip()
    if "." not in stripped:
        return None
    raw_id = stripped.split(".", 1)[0]
    if not raw_id.isdigit():
        return None
    return int(raw_id)


def _build_goal_plan_options(target_amount: int, target_date: date) -> dict[str, int]:
    months = _months_until(target_date)
    base = max(1, math.ceil(target_amount / months))
    return {
        "easy": base,
        "medium": max(base + 1, math.ceil(base * 1.1)),
        "fast": max(base + 1, math.ceil(base * 1.25)),
    }


def _months_until(target_date: date) -> int:
    today = date.today()
    months = (target_date.year - today.year) * 12 + (target_date.month - today.month)
    if target_date.day >= today.day:
        months += 1
    return max(months, 1)


def _goal_plan_prompt(
    target_amount: int,
    target_date: date,
    plan_options: dict[str, int],
    saving_day: int,
) -> str:
    months = _months_until(target_date)
    return (
        f"До {_format_date(target_date)} осталось примерно {months} мес.\n"
        f"Цель: {_format_money(target_amount)}\n"
        f"День накопления: {saving_day} число\n"
        "Чем больше сумма — тем быстрее достигнешь цели.\n\n"
        f"{GOAL_PLAN_EASY} — {_format_money(plan_options['easy'])} в месяц\n"
        "минимальный комфортный платёж\n"
        f"{GOAL_PLAN_MEDIUM} — {_format_money(plan_options['medium'])} в месяц\n"
        "баланс скорости и нагрузки\n"
        f"{GOAL_PLAN_FAST} — {_format_money(plan_options['fast'])} в месяц\n"
        "быстрее, но дороже\n"
        f"{GOAL_PLAN_MANUAL} — задать вручную"
    )


def _filter_transactions(items: list[dict], period: str) -> list[dict]:
    if period == OPERATIONS_ALL:
        return items
    now = datetime.now()
    if period == OPERATIONS_TODAY:
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    elif period == OPERATIONS_WEEK:
        start = now - timedelta(days=7)
    else:
        start = now - timedelta(days=30)
    filtered: list[dict] = []
    for item in items:
        created_at = _parse_datetime(item.get("created_at"))
        if created_at is not None and created_at >= start:
            filtered.append(item)
    return filtered


def _build_smart_insights(
    *,
    stats: dict,
    transactions: list[dict],
    goals: list[dict],
    mandatory: list[dict],
) -> list[str]:
    today = date.today()
    this_month_expenses = [
        item for item in transactions
        if item["direction"] == "expense" and _is_same_month(item.get("created_at"), today)
    ]
    spent_this_month = sum(int(item["amount"]) for item in this_month_expenses)
    days_passed = max(today.day, 1)
    avg_daily_spend = spent_this_month / days_passed if spent_this_month else 0
    days_left = max(_days_left_in_month(today), 0)
    projected_rest = int(round(avg_daily_spend * days_left))

    projected_end_balance = (
        int(stats["current_balance"])
        - projected_rest
    )

    insights: list[str] = []
    total_goal_monthly = sum(int(goal.get("planned_monthly_amount") or 0) for goal in goals if not goal.get("is_completed"))
    if goals and projected_end_balance < total_goal_monthly:
        insights.append("Ты не накопишь на цель при текущих тратах")

    next_due = _next_due_mandatory(mandatory, today)
    if next_due is not None:
        title, amount, due_date = next_due
        if due_date == today + timedelta(days=1):
            insights.append(f"Завтра платёж: {_format_money(amount)}")
        elif due_date == today:
            insights.append(f"Сегодня платёж: {_format_money(amount)}")

    streak = _no_extra_spend_streak(transactions, today)
    if streak >= 2:
        insights.append(f"🔥 {streak} дней без лишних трат")

    return insights


def _parse_datetime(raw_value: str | None) -> datetime | None:
    if not raw_value:
        return None
    normalized = raw_value.replace("Z", "+00:00")
    try:
        value = datetime.fromisoformat(normalized)
    except ValueError:
        return None
    if value.tzinfo is not None:
        return value.astimezone().replace(tzinfo=None)
    return value


def _is_same_month(raw_value: str | None, today: date) -> bool:
    dt = _parse_datetime(raw_value)
    return dt is not None and dt.year == today.year and dt.month == today.month


def _days_left_in_month(today: date) -> int:
    next_month = today.replace(day=28) + timedelta(days=4)
    month_end = next_month - timedelta(days=next_month.day)
    return month_end.day - today.day


def _next_due_mandatory(mandatory: list[dict], today: date) -> tuple[str, int, date] | None:
    candidates: list[tuple[str, int, date]] = []
    for item in mandatory:
        billing_day = int(item["billing_day"])
        due_date = _closest_due_date(today, billing_day)
        candidates.append((str(item["title"]), int(item["monthly_amount"]), due_date))
    if not candidates:
        return None
    return min(candidates, key=lambda item: item[2])


def _closest_due_date(today: date, billing_day: int) -> date:
    this_month = _safe_billing_date(today.year, today.month, billing_day)
    if this_month >= today:
        return this_month
    next_month_anchor = today.replace(day=28) + timedelta(days=4)
    return _safe_billing_date(next_month_anchor.year, next_month_anchor.month, billing_day)


def _safe_billing_date(year: int, month: int, billing_day: int) -> date:
    next_month_anchor = date(year, month, 28) + timedelta(days=4)
    month_end = next_month_anchor - timedelta(days=next_month_anchor.day)
    return date(year, month, min(max(billing_day, 1), month_end.day))


def _no_extra_spend_streak(transactions: list[dict], today: date) -> int:
    daily_totals: dict[date, int] = {}
    for item in transactions:
        if item["direction"] != "expense":
            continue
        dt = _parse_datetime(item.get("created_at"))
        if dt is None:
            continue
        daily_totals[dt.date()] = daily_totals.get(dt.date(), 0) + int(item["amount"])

    streak = 0
    cursor = today
    threshold = 1000
    while True:
        if daily_totals.get(cursor, 0) > threshold:
            break
        streak += 1
        cursor = cursor - timedelta(days=1)
        if streak >= 30:
            break
    return streak


def _period_title(period: str) -> str:
    titles = {
        OPERATIONS_TODAY: "сегодня",
        OPERATIONS_WEEK: "неделя",
        OPERATIONS_MONTH: "месяц",
        OPERATIONS_ALL: "всё время",
    }
    return titles.get(period, "всё время")


def _format_money(amount: int) -> str:
    return f"{amount:,}".replace(",", " ") + " ₽"


def _format_date(value: str | date) -> str:
    parsed = date.fromisoformat(value) if isinstance(value, str) else value
    return parsed.strftime("%d.%m.%Y")


def _format_transaction_line(item: dict) -> str:
    sign = "+" if item["direction"] == "income" else "-"
    label = item["category"]
    if item.get("note"):
        label = f"{label} → {item['note']}"
    return f"{sign}{_format_money(item['amount'])} {label}"


def _format_goal_created(goal: dict) -> str:
    lines = [
        "✅ План выбран",
        f"{_format_money(goal['planned_monthly_amount'] or 0)} / месяц" if goal.get("planned_monthly_amount") else "План сохранён",
        "",
        "✅ Цель создана",
        goal["title"],
        f"Цель: {_format_money(goal['target_amount'])}",
        f"Осталось: {_format_money(goal['remaining_amount'])}",
    ]
    if goal.get("target_date"):
        lines.append(f"Срок: {_format_date(goal['target_date'])}")
    if goal.get("planned_monthly_amount"):
        lines.append(f"Платёж: {_format_money(goal['planned_monthly_amount'])} в месяц")
    if goal.get("saving_day"):
        lines.append(f"День накопления: {goal['saving_day']} число")
    return "\n".join(lines)


def _format_goal_contribution(result: dict, amount: int) -> str:
    goal = result["goal"]
    return (
        f"✅ Цель пополнена: +{_format_money(amount)}\n"
        f"{goal['title']}: {_format_money(goal['current_amount'])} / {_format_money(goal['target_amount'])}\n"
        f"💰 Баланс: {_format_money(result['current_balance'])}\n"
        f"💸 Можно тратить: {_format_money(result['safe_to_spend'])}"
    )


def _format_goal_management_card(goal: dict) -> str:
    lines = [
        f"🎯 {goal['title']}",
        f"Сохранено: {_format_money(goal['current_amount'])} из {_format_money(goal['target_amount'])}",
    ]
    if goal.get("target_date"):
        lines.append(f"Срок: {_format_date(goal['target_date'])}")
    if goal.get("planned_monthly_amount"):
        lines.append(f"Платёж: {_format_money(goal['planned_monthly_amount'])} в месяц")
    if goal.get("saving_day"):
        lines.append(f"День накопления: {goal['saving_day']} число")
    return "\n".join(lines)


def _format_last_edit_result(result: dict) -> str:
    return (
        "✅ Операция обновлена\n"
        f"{_format_transaction_line(result['transaction'])}\n"
        f"💰 Баланс: {_format_money(result['current_balance'])}\n"
        f"💸 Можно тратить: {_format_money(result['safe_to_spend'])}"
    )


def _format_mandatory_finish(summary: dict) -> str:
    items = list(summary.get("items", []))
    lines = ["✅ Готово", ""]
    if not items:
        lines.append("Ты пока ничего не добавил.")
        return "\n".join(lines)

    lines.append("Ты добавил:")
    lines.append("")
    for item in items:
        lines.append(
            f"* {item['title']} — {_format_money(int(item['monthly_amount']))} "
            f"({item['billing_day']} число)"
        )
    return "\n".join(lines)


def _normalize(text: str) -> str:
    return " ".join(text.strip().lower().split()).replace("?", "")


def _keyboard_for_backend_buttons(buttons: list[str]) -> ReplyKeyboardMarkup:
    width = 1 if len(buttons) > 4 or any(len(button) > 18 for button in buttons) else 2
    return temporary_keyboard(buttons, width=width)


async def _show_api_error(
    message: Message,
    error: BotApiError,
    *,
    reply_markup: ReplyKeyboardMarkup | None = None,
) -> None:
    await message.answer(
        error.user_message,
        reply_markup=reply_markup if reply_markup is not None else remove_keyboard(),
    )
