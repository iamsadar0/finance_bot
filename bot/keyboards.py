from __future__ import annotations

from aiogram.types import KeyboardButton, ReplyKeyboardMarkup, ReplyKeyboardRemove


MENU_ADD_EXPENSE = "💸 Добавить расход"
MENU_ADD_INCOME = "💰 Добавить доход"
MENU_TOTAL = "🧾 Итог"
MENU_STATS = "📊 Статистика"
MENU_ALL_OPERATIONS = "📜 Все операции"
MENU_GOALS = "🎯 Цели"
MENU_MANDATORY = "📉 Обязательные расходы"
MENU_EDIT_LAST = "✏️ Изменить последнее"
MENU_SETTINGS = "⚙️ Настройки"

GOALS_ADD = "➕ Новая цель"
GOALS_TOP_UP = "💵 Пополнить цель"
GOALS_MANAGE = "⚙️ Управлять целями"

MANDATORY_ADD = "➕ Добавить"
MANDATORY_MANAGE = "⚙️ Изменить"

SETTINGS_CHANGE_BALANCE = "💰 Изменить баланс"
SETTINGS_CHANGE_MANDATORY = "📉 Обязательные расходы"
SETTINGS_CHANGE_GOALS = "🎯 Управление целями"
SETTINGS_CHANGE_MODE = "🔄 Режим"
SETTINGS_EDIT_LAST = "✏️ Изменить последнюю операцию"
SETTINGS_RESET_ALL = "🗑 Сброс"

BACK_TO_MENU = "⬅️ В меню"
BACK = "⬅️ Назад"
CANCEL = "❌ Отмена"
DONE = "✅ Готово"

YES = "Да"
NO = "Нет"

MODE_SIMPLE = "🟢 Простой режим"
MODE_SMART = "🔵 Умный режим"

EDIT_AMOUNT = "Сумма"
EDIT_TITLE = "Название"
EDIT_CATEGORY = "Категорию"

MANDATORY_EDIT_TITLE = "Название"
MANDATORY_EDIT_AMOUNT = "Сумму"
MANDATORY_EDIT_DAY = "День списания"
MANDATORY_DELETE = "Удалить"

NEW_CATEGORY = "➕ Новая категория"

OPERATIONS_TODAY = "Сегодня"
OPERATIONS_WEEK = "Неделя"
OPERATIONS_MONTH = "Месяц"
OPERATIONS_ALL = "Всё время"

RETRY_AMOUNT = "🔁 Ввести другую сумму"

GOAL_EDIT_TITLE = "✏️ Изменить название"
GOAL_EDIT_TARGET = "💰 Изменить сумму"
GOAL_EDIT_DATE = "📅 Изменить срок"
GOAL_DELETE = "❌ Удалить"

GOAL_PLAN_EASY = "🟢 Лёгкий"
GOAL_PLAN_MEDIUM = "🟡 Средний"
GOAL_PLAN_FAST = "🔴 Быстрый"
GOAL_PLAN_MANUAL = "✍️ Вручную"

GOAL_SAME_DAY = "Использовать тот же день"
GOAL_NEW_DAY = "Ввести новый"

GOAL_TERM_1_MONTH = "1 месяц"
GOAL_TERM_3_MONTHS = "3 месяца"
GOAL_TERM_6_MONTHS = "6 месяцев"
GOAL_TERM_1_YEAR = "1 год"
GOAL_TERM_CUSTOM_DATE = "Ввести дату"


def temporary_keyboard(
    buttons: list[str],
    *,
    width: int = 2,
    placeholder: str = "Выбери вариант",
) -> ReplyKeyboardMarkup:
    rows: list[list[KeyboardButton]] = []
    for index in range(0, len(buttons), width):
        chunk = buttons[index : index + width]
        rows.append([KeyboardButton(text=button) for button in chunk])

    return ReplyKeyboardMarkup(
        keyboard=rows,
        resize_keyboard=True,
        one_time_keyboard=True,
        input_field_placeholder=placeholder,
    )


def main_menu_keyboard(mode: str = "smart") -> ReplyKeyboardMarkup:
    if mode == "simple":
        rows = [
            [KeyboardButton(text=MENU_ADD_EXPENSE), KeyboardButton(text=MENU_ADD_INCOME)],
            [KeyboardButton(text=MENU_ALL_OPERATIONS), KeyboardButton(text=MENU_TOTAL)],
            [KeyboardButton(text=MENU_SETTINGS)],
        ]
    else:
        rows = [
            [KeyboardButton(text=MENU_ADD_EXPENSE), KeyboardButton(text=MENU_ADD_INCOME)],
            [KeyboardButton(text=MENU_MANDATORY), KeyboardButton(text=MENU_ALL_OPERATIONS)],
            [KeyboardButton(text=MENU_STATS), KeyboardButton(text=MENU_GOALS)],
            [KeyboardButton(text=MENU_SETTINGS)],
        ]

    return ReplyKeyboardMarkup(
        keyboard=rows,
        resize_keyboard=True,
        input_field_placeholder="Выбери действие",
    )


def settings_keyboard(mode: str = "smart") -> ReplyKeyboardMarkup:
    rows = [[KeyboardButton(text=SETTINGS_CHANGE_BALANCE)]]
    if mode == "smart":
        rows.extend(
            [
                [KeyboardButton(text=SETTINGS_CHANGE_MANDATORY)],
                [KeyboardButton(text=SETTINGS_CHANGE_GOALS)],
            ]
        )
    rows.extend(
        [
            [KeyboardButton(text=SETTINGS_CHANGE_MODE)],
            [KeyboardButton(text=SETTINGS_EDIT_LAST)],
            [KeyboardButton(text=SETTINGS_RESET_ALL)],
            [KeyboardButton(text=BACK_TO_MENU)],
        ]
    )

    return ReplyKeyboardMarkup(
        keyboard=rows,
        resize_keyboard=True,
        one_time_keyboard=True,
        input_field_placeholder="Настройки",
    )


def mode_keyboard() -> ReplyKeyboardMarkup:
    return temporary_keyboard(
        [MODE_SIMPLE, MODE_SMART, BACK],
        width=1,
        placeholder="Выбери режим",
    )


def cancel_keyboard() -> ReplyKeyboardMarkup:
    return temporary_keyboard([CANCEL], width=1, placeholder="Можно отменить")


def done_cancel_keyboard() -> ReplyKeyboardMarkup:
    return temporary_keyboard([DONE, CANCEL], width=1, placeholder="Заверши или отмени")


def edit_last_keyboard() -> ReplyKeyboardMarkup:
    return temporary_keyboard([EDIT_TITLE, EDIT_AMOUNT, EDIT_CATEGORY, CANCEL], width=1)


def goals_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=GOALS_ADD), KeyboardButton(text=GOALS_TOP_UP)],
            [KeyboardButton(text=GOALS_MANAGE)],
            [KeyboardButton(text=BACK_TO_MENU)],
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
        input_field_placeholder="Выбери действие с целями",
    )


def mandatory_keyboard(has_items: bool) -> ReplyKeyboardMarkup:
    rows = [[KeyboardButton(text=MANDATORY_ADD)]]
    if has_items:
        rows.append([KeyboardButton(text=MANDATORY_MANAGE)])
    rows.append([KeyboardButton(text=BACK_TO_MENU)])
    return ReplyKeyboardMarkup(
        keyboard=rows,
        resize_keyboard=True,
        one_time_keyboard=True,
        input_field_placeholder="Обязательные расходы",
    )


def mandatory_actions_keyboard() -> ReplyKeyboardMarkup:
    return temporary_keyboard(
        [MANDATORY_EDIT_TITLE, MANDATORY_EDIT_AMOUNT, MANDATORY_EDIT_DAY, MANDATORY_DELETE, BACK, CANCEL],
        width=1,
        placeholder="Что изменить",
    )


def operations_keyboard() -> ReplyKeyboardMarkup:
    return temporary_keyboard(
        [OPERATIONS_TODAY, OPERATIONS_WEEK, OPERATIONS_MONTH, OPERATIONS_ALL, BACK_TO_MENU],
        width=2,
        placeholder="Выбери период",
    )


def retry_cancel_keyboard() -> ReplyKeyboardMarkup:
    return temporary_keyboard([RETRY_AMOUNT, CANCEL], width=1)


def goal_actions_keyboard() -> ReplyKeyboardMarkup:
    return temporary_keyboard(
        [GOAL_EDIT_TITLE, GOAL_EDIT_TARGET, GOAL_EDIT_DATE, GOAL_DELETE, BACK, CANCEL],
        width=1,
        placeholder="Что изменить в цели",
    )


def goal_plan_keyboard() -> ReplyKeyboardMarkup:
    return temporary_keyboard(
        [GOAL_PLAN_EASY, GOAL_PLAN_MEDIUM, GOAL_PLAN_FAST, GOAL_PLAN_MANUAL, BACK, CANCEL],
        width=1,
        placeholder="Выбери темп накопления",
    )


def goal_term_keyboard() -> ReplyKeyboardMarkup:
    return temporary_keyboard(
        [
            GOAL_TERM_1_MONTH,
            GOAL_TERM_3_MONTHS,
            GOAL_TERM_6_MONTHS,
            GOAL_TERM_1_YEAR,
            GOAL_TERM_CUSTOM_DATE,
            BACK,
            CANCEL,
        ],
        width=1,
        placeholder="Выбери срок",
    )


def goal_saving_day_keyboard() -> ReplyKeyboardMarkup:
    return temporary_keyboard(
        [GOAL_SAME_DAY, GOAL_NEW_DAY, BACK, CANCEL],
        width=1,
        placeholder="Выбери день накопления",
    )


def yes_no_keyboard() -> ReplyKeyboardMarkup:
    return temporary_keyboard([YES, NO], width=2)


def remove_keyboard() -> ReplyKeyboardRemove:
    return ReplyKeyboardRemove()
