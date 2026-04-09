from __future__ import annotations

from sqlalchemy.orm import Session

from ..models import FinanceCategoryAlias, FinanceProfile, FinanceTransaction
from ..schemas import FinanceChatResponse
from .parser import (
    DEFAULT_CATEGORY_BUTTONS,
    parse_transaction_message,
    normalize_answer,
)


YES_ANSWERS = {"да", "yes", "y", "ага", "конечно"}
NO_ANSWERS = {"нет", "no", "n", "неа"}
START_ANSWERS = {"/start", "start", "старт"}
SETTINGS_ANSWERS = {"настройка", "перенастройка", "settings"}
BALANCE_ANSWERS = {"баланс", "главная", "меню", "/balance"}
HELP_ANSWERS = {"помощь", "help", "?"}
EXPENSE_DIRECTION_ANSWERS = {"расход", "трата", "потратил", "минус"}
INCOME_DIRECTION_ANSWERS = {"доход", "приход", "пополнил", "плюс"}
CUSTOM_FREQUENCY_ANSWERS = {"другое", "🔹 другое", "другое (ввести вручную)"}
NEW_CATEGORY_ANSWERS = {"новая категория", "➕ новая категория"}
MODE_SIMPLE_ANSWERS = {
    "simple",
    "простой",
    "🟢 простой режим",
    "простой режим",
}
POPULAR_INCOME_FREQUENCIES = [
    "1 раз",
    "2 раза",
    "4 раза",
    "Другое",
]
MODE_SMART_ANSWERS = {
    "smart",
    "умный",
    "🔵 умный режим",
    "умный режим",
}


def process_chat_message(
    db: Session,
    telegram_user_id: int,
    text: str,
    force_category_review: bool = False,
) -> FinanceChatResponse:
    message_text = (text or "").strip()
    normalized = normalize_answer(message_text)

    profile, created = get_or_create_profile(db, telegram_user_id)
    if created:
        return _start_onboarding(db, profile)

    if normalized in START_ANSWERS:
        if profile.onboarding_completed:
            _clear_pending(profile)
            db.commit()
            return _response(_dashboard_text(profile), remove_keyboard=True)
        return _start_onboarding(db, profile)

    if normalized in SETTINGS_ANSWERS:
        return _start_onboarding(db, profile)

    if profile.pending_action == "direction":
        return _handle_pending_direction(db, profile, normalized)

    if profile.pending_action == "category":
        return _handle_pending_category(db, profile, message_text)

    if profile.pending_action == "category_custom":
        return _handle_pending_custom_category(db, profile, message_text)

    if not profile.onboarding_completed:
        return _handle_onboarding(db, profile, message_text)

    return _handle_regular_message(
        db,
        profile,
        message_text,
        normalized,
        force_category_review=force_category_review,
    )


def get_or_create_profile(
    db: Session,
    telegram_user_id: int,
) -> tuple[FinanceProfile, bool]:
    profile = (
        db.query(FinanceProfile)
        .filter(FinanceProfile.telegram_user_id == telegram_user_id)
        .first()
    )
    if profile is not None:
        return profile, False

    profile = FinanceProfile(
        telegram_user_id=telegram_user_id,
        onboarding_step="has_main_income",
        onboarding_completed=False,
        mode="smart",
        current_balance=0,
        mandatory_expenses_amount=0,
    )
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return profile, True


def calculate_safe_to_spend(db: Session, telegram_user_id: int) -> int:
    profile, _ = get_or_create_profile(db, telegram_user_id)
    return _safe_to_spend(profile)


def format_money(amount: int) -> str:
    return f"{amount:,}".replace(",", " ") + " ₽"


def _start_onboarding(db: Session, profile: FinanceProfile) -> FinanceChatResponse:
    _clear_pending(profile)
    profile.onboarding_completed = False
    profile.onboarding_step = "has_main_income"
    db.commit()
    return _response(
        "Привет! Давай быстро настроим бота.\n"
        "У тебя есть основной доход?",
        buttons=["Да", "Нет"],
    )


def _handle_onboarding(
    db: Session,
    profile: FinanceProfile,
    message_text: str,
) -> FinanceChatResponse:
    step = profile.onboarding_step or "has_main_income"
    normalized = normalize_answer(message_text)

    if step == "has_main_income":
        answer = _parse_yes_no(normalized)
        if answer is None:
            return _response(
                "У тебя есть основной доход?",
                buttons=["Да", "Нет"],
            )

        profile.has_main_income = answer
        if answer:
            profile.onboarding_step = "main_income_amount"
            db.commit()
            return _response("Сколько примерно в месяц?")

        profile.main_income_amount = None
        profile.main_income_frequency = None
        profile.onboarding_step = "has_extra_income"
        db.commit()
        return _response("Есть дополнительный доход?", buttons=["Да", "Нет"])

    if step == "main_income_amount":
        amount = _parse_non_negative_amount(message_text, allow_zero=False)
        if amount is None:
            return _response("Нужна сумма цифрами. Например: 75 000")

        profile.main_income_amount = amount
        profile.onboarding_step = "main_income_frequency"
        db.commit()
        return _response(
            "Сколько раз в месяц приходит доход?",
            buttons=POPULAR_INCOME_FREQUENCIES,
        )

    if step == "main_income_frequency":
        if normalized in CUSTOM_FREQUENCY_ANSWERS:
            profile.onboarding_step = "main_income_frequency_custom"
            db.commit()
            return _response("Напиши свой вариант.\nНапример: 3 раза в месяц")

        if not normalized:
            return _response(
                "Сколько раз в месяц приходит доход?",
                buttons=POPULAR_INCOME_FREQUENCIES,
            )

        frequency_map = {
            "1 раз": "1 раз в месяц",
            "2 раза": "2 раза в месяц",
            "4 раза": "4 раза в месяц",
        }
        profile.main_income_frequency = frequency_map.get(message_text.strip(), message_text.strip())
        profile.onboarding_step = "has_extra_income"
        db.commit()
        return _response("Есть дополнительный доход?", buttons=["Да", "Нет"])

    if step == "main_income_frequency_custom":
        if not normalized:
            return _response("Напиши свой вариант.\nНапример: 3 раза в месяц")

        profile.main_income_frequency = message_text.strip()
        profile.onboarding_step = "has_extra_income"
        db.commit()
        return _response("Есть дополнительный доход?", buttons=["Да", "Нет"])

    if step == "has_extra_income":
        answer = _parse_yes_no(normalized)
        if answer is None:
            return _response(
                "Есть дополнительный доход?",
                buttons=["Да", "Нет"],
            )

        profile.has_extra_income = answer
        if answer:
            profile.onboarding_step = "extra_income_amount"
            db.commit()
            return _response("Сколько примерно приходит дополнительно в месяц?")

        profile.extra_income_amount = None
        profile.onboarding_step = "current_balance"
        db.commit()
        return _response("Сколько у тебя сейчас денег?")

    if step == "extra_income_amount":
        amount = _parse_non_negative_amount(message_text, allow_zero=False)
        if amount is None:
            return _response("Напиши сумму цифрами. Например: 6 000")

        profile.extra_income_amount = amount
        profile.onboarding_step = "current_balance"
        db.commit()
        return _response("Сколько у тебя сейчас денег?")

    if step == "current_balance":
        amount = _parse_non_negative_amount(message_text, allow_zero=True)
        if amount is None:
            return _response("Нужна сумма цифрами. Например: 60 000")

        profile.current_balance = amount
        profile.onboarding_step = "add_mandatory_expenses"
        db.commit()
        return _response("Хочешь добавить обязательные расходы?", buttons=["Да", "Нет"])

    if step == "add_mandatory_expenses":
        answer = _parse_yes_no(normalized)
        if answer is None:
            return _response(
                "Хочешь добавить обязательные расходы?",
                buttons=["Да", "Нет"],
            )

        if answer:
            profile.onboarding_step = "mandatory_expenses_amount"
            db.commit()
            return _response(
                "Добавь обязательные расходы:\n\n"
                "Примеры:\n"
                "квартира 12 000 5\n"
                "телефон 500 10\n\n"
                "где день — это число месяца, когда нужно оплатить "
                "(например, 5 число каждого месяца)\n\n"
                "Когда закончишь — нажми «Готово»"
            )

        profile.mandatory_expenses_amount = 0
        profile.onboarding_step = "select_mode"
        db.commit()
        return _response(
            "Выбери режим.\n"
            "🟢 Простой режим:\n"
            "— просто записываешь доходы и расходы\n"
            "— без анализа\n\n"
            "🔵 Умный режим:\n"
            "— показывает сколько можно тратить\n"
            "— учитывает цели и обязательные расходы\n"
            "— предупреждает о перерасходе",
            buttons=["🟢 Простой режим", "🔵 Умный режим"],
        )

    if step == "mandatory_expenses_amount":
        amount = _parse_non_negative_amount(message_text, allow_zero=True)
        if amount is None:
            return _response("Нужна итоговая сумма. Например: 10 000 или 0")

        profile.mandatory_expenses_amount = amount
        profile.onboarding_step = "select_mode"
        db.commit()
        return _response(
            "Выбери режим.\n"
            "🟢 Простой режим:\n"
            "— просто записываешь доходы и расходы\n"
            "— без анализа\n\n"
            "🔵 Умный режим:\n"
            "— показывает сколько можно тратить\n"
            "— учитывает цели и обязательные расходы\n"
            "— предупреждает о перерасходе",
            buttons=["🟢 Простой режим", "🔵 Умный режим"],
        )

    if step == "select_mode":
        mode = _parse_mode(normalized)
        if mode is None:
            return _response(
                "Выбери режим: 🟢 Простой режим или 🔵 Умный режим.",
                buttons=["🟢 Простой режим", "🔵 Умный режим"],
            )

        profile.mode = mode
        profile.onboarding_completed = True
        profile.onboarding_step = None
        _clear_pending(profile)
        db.commit()
        if mode == "simple":
            return _response(
                "Готово. Бот настроен.\n\n"
                "Ты можешь писать так:\n\n"
                "900 еда торт — это расход\n"
                "+40 000 — это доход\n\n"
                "Я автоматически всё распознаю и запишу\n\n"
                + _dashboard_text(profile),
                remove_keyboard=True,
            )
        return _response(
            "Готово. Бот настроен.\n" + _dashboard_text(profile),
            remove_keyboard=True,
        )

    profile.onboarding_step = "has_main_income"
    db.commit()
    return _response(
        "Давай начнем заново.\nУ тебя есть основной доход?",
        buttons=["Да", "Нет"],
    )


def _handle_regular_message(
    db: Session,
    profile: FinanceProfile,
    message_text: str,
    normalized: str,
    *,
    force_category_review: bool = False,
) -> FinanceChatResponse:
    if normalized in BALANCE_ANSWERS:
        return _response(_dashboard_text(profile), remove_keyboard=True)

    if normalized in HELP_ANSWERS:
        return _response(
            "Примеры:\n"
            "500 еда торт\n"
            "+40 000\n"
            "баланс",
            remove_keyboard=True,
        )

    aliases = {alias.alias: alias.category for alias in profile.category_aliases}
    parsed = parse_transaction_message(
        message_text,
        known_expense_aliases=aliases,
        force_expense_category_review=force_category_review,
    )

    if parsed.needs_direction:
        profile.pending_action = "direction"
        profile.pending_amount = parsed.amount
        profile.pending_label = None
        db.commit()
        return _response("Это доход или расход?", buttons=["Доход", "Расход"])

    if parsed.needs_category_for:
        profile.pending_action = "category"
        profile.pending_amount = parsed.amount
        profile.pending_label = parsed.needs_category_for
        db.commit()
        return _response(
            f"К какой категории отнести «{parsed.needs_category_for}»?",
            buttons=_category_choice_buttons(profile),
        )

    if parsed.error:
        if parsed.error == "multiline":
            return _response(
                "Каждая строка должна быть отдельной записью.\n"
                "Например:\n"
                "еда 500\n"
                "такси 300"
            )
        return _response(
            "Я не понял запись.\n"
            "Попробуй так: 900 еда торт или +40 000",
            remove_keyboard=True,
        )

    return _register_transaction(
        db=db,
        profile=profile,
        direction=parsed.direction or "expense",
        amount=parsed.amount or 0,
        category=parsed.category or "Прочее",
        note=parsed.note,
    )


def _handle_pending_direction(
    db: Session,
    profile: FinanceProfile,
    normalized: str,
) -> FinanceChatResponse:
    if normalized in EXPENSE_DIRECTION_ANSWERS:
        direction = "expense"
    elif normalized in INCOME_DIRECTION_ANSWERS:
        direction = "income"
    else:
        return _response("Это доход или расход?", buttons=["Доход", "Расход"])

    amount = profile.pending_amount or 0
    _clear_pending(profile)
    return _register_transaction(
        db=db,
        profile=profile,
        direction=direction,
        amount=amount,
        category="Доход" if direction == "income" else "Прочее",
        note=None,
    )


def _handle_pending_category(
    db: Session,
    profile: FinanceProfile,
    message_text: str,
) -> FinanceChatResponse:
    normalized = normalize_answer(message_text)
    if normalized in NEW_CATEGORY_ANSWERS:
        profile.pending_action = "category_custom"
        db.commit()
        return _response(
            f"Напиши новую категорию для «{profile.pending_label or 'операции'}».",
            remove_keyboard=True,
        )

    category = _normalize_category_choice(message_text)
    if category is None:
        return _response(
            "Выбери категорию или напиши её текстом.",
            buttons=_category_choice_buttons(profile),
        )

    alias_key = normalize_answer(profile.pending_label or "")
    if not alias_key:
        _clear_pending(profile)
        db.commit()
        return _response(_dashboard_text(profile), remove_keyboard=True)

    alias = (
        db.query(FinanceCategoryAlias)
        .filter(
            FinanceCategoryAlias.profile_id == profile.id,
            FinanceCategoryAlias.alias == alias_key,
        )
        .first()
    )
    if alias is None:
        alias = FinanceCategoryAlias(
            profile_id=profile.id,
            alias=alias_key,
            category=category,
        )
        db.add(alias)
    else:
        alias.category = category

    amount = profile.pending_amount or 0
    note = _resolved_pending_note(profile.pending_label, category)
    _clear_pending(profile)
    return _register_transaction(
        db=db,
        profile=profile,
        direction="expense",
        amount=amount,
        category=category,
        note=note,
    )


def _handle_pending_custom_category(
    db: Session,
    profile: FinanceProfile,
    message_text: str,
) -> FinanceChatResponse:
    category = message_text.strip()
    if not category:
        return _response("Напиши новую категорию одним сообщением.")

    alias_key = normalize_answer(profile.pending_label or "")
    if alias_key:
        alias = (
            db.query(FinanceCategoryAlias)
            .filter(
                FinanceCategoryAlias.profile_id == profile.id,
                FinanceCategoryAlias.alias == alias_key,
            )
            .first()
        )
        if alias is None:
            alias = FinanceCategoryAlias(
                profile_id=profile.id,
                alias=alias_key,
                category=category.capitalize(),
            )
            db.add(alias)
        else:
            alias.category = category.capitalize()

    amount = profile.pending_amount or 0
    note = _resolved_pending_note(profile.pending_label, category.capitalize())
    _clear_pending(profile)
    return _register_transaction(
        db=db,
        profile=profile,
        direction="expense",
        amount=amount,
        category=category.capitalize(),
        note=note,
    )


def _register_transaction(
    db: Session,
    profile: FinanceProfile,
    direction: str,
    amount: int,
    category: str,
    note: str | None,
) -> FinanceChatResponse:
    if amount <= 0:
        return _response("Сумма должна быть больше нуля.")

    if direction == "expense" and profile.current_balance < amount:
        return _response(_insufficient_funds_text(profile.current_balance, amount))

    delta = amount if direction == "income" else -amount
    projected_balance = profile.current_balance + delta
    projected_safe_to_spend_raw = _raw_safe_to_spend(profile, balance_override=projected_balance)
    should_warn_budget = (
        profile.mode == "smart"
        and direction == "expense"
        and projected_safe_to_spend_raw < 0
    )
    profile.current_balance += delta
    transaction = FinanceTransaction(
        profile_id=profile.id,
        direction=direction,
        amount=amount,
        category=category,
        note=note,
    )
    db.add(transaction)
    db.commit()
    db.refresh(profile)

    icon = "📈" if direction == "income" else "📉"
    label = "Доход" if direction == "income" else "Расход"
    sign = "+" if direction == "income" else "-"

    if profile.mode == "simple":
        return _response(
            "✅ Записано\n"
            f"💰 Баланс: {format_money(profile.current_balance)}",
            remove_keyboard=True,
        )

    lines = [
        "✅ Записано",
        f"{icon} {label}: {sign}{format_money(amount)}",
        f"💰 Баланс: {format_money(profile.current_balance)}",
    ]
    category_line = category
    if note:
        category_line = f"{category} → {note}"
    if category_line and not (direction == "income" and category == "Доход" and not note):
        lines.insert(2, category_line)
    lines.append(f"💸 Можно тратить: {format_money(_safe_to_spend(profile))}")
    if should_warn_budget:
        lines.append("⚠️ Ты выходишь за бюджет")

    return _response("\n".join(lines), remove_keyboard=True)


def _dashboard_text(profile: FinanceProfile) -> str:
    base = f"💰 Баланс: {format_money(profile.current_balance)}"
    if profile.mode == "smart":
        base += f" | 💸 Можно тратить: {format_money(_safe_to_spend(profile))}"
    return base + " | Напиши: 900 еда торт или +40 000"


def _safe_to_spend(profile: FinanceProfile) -> int:
    return profile.safe_to_spend


def _raw_safe_to_spend(profile: FinanceProfile, *, balance_override: int | None = None) -> int:
    current_balance = profile.current_balance if balance_override is None else balance_override
    monthly_goal_commitment = sum(
        goal.planned_monthly_amount or 0
        for goal in profile.goals
        if not goal.is_completed
    )
    return current_balance - profile.mandatory_expenses_amount - monthly_goal_commitment


def _clear_pending(profile: FinanceProfile) -> None:
    profile.pending_action = None
    profile.pending_amount = None
    profile.pending_label = None


def _resolved_pending_note(label: str | None, category: str) -> str | None:
    normalized_label = normalize_answer(label or "")
    normalized_category = normalize_answer(category)
    if not normalized_label:
        return None
    if normalized_label == normalized_category:
        return None
    return label


def _category_choice_buttons(profile: FinanceProfile) -> list[str]:
    buttons = list(DEFAULT_CATEGORY_BUTTONS)
    seen = {normalize_answer(button) for button in buttons}

    learned_categories = {
        alias.category.strip()
        for alias in profile.category_aliases
        if alias.category and alias.category.strip()
    }
    learned_categories.update(
        transaction.category.strip()
        for transaction in profile.transactions
        if transaction.direction == "expense" and transaction.category and transaction.category.strip()
    )

    for category in sorted(learned_categories, key=lambda value: value.lower()):
        normalized = normalize_answer(category)
        if normalized in seen:
            continue
        buttons.append(category)
        seen.add(normalized)

    buttons.append("➕ Новая категория")
    return buttons


def _parse_yes_no(normalized: str) -> bool | None:
    if normalized in YES_ANSWERS:
        return True
    if normalized in NO_ANSWERS:
        return False
    return None


def _parse_mode(normalized: str) -> str | None:
    if normalized in MODE_SIMPLE_ANSWERS:
        return "simple"
    if normalized in MODE_SMART_ANSWERS:
        return "smart"
    return None


def _normalize_category_choice(raw_value: str) -> str | None:
    normalized = normalize_answer(raw_value)
    if not normalized:
        return None

    category_map = {
        "еда": "Еда",
        "транспорт": "Транспорт",
        "дом": "Дом",
        "здоровье": "Здоровье",
        "развлечения": "Развлечения",
        "прочее": "Прочее",
        "другое": "Прочее",
    }
    return category_map.get(normalized, raw_value.strip().capitalize())


def _parse_non_negative_amount(raw_value: str, *, allow_zero: bool) -> int | None:
    cleaned = raw_value.strip().replace("₽", "").replace(" ", "").replace(",", ".")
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


def _insufficient_funds_text(balance: int, attempted_amount: int) -> str:
    return (
        "❌ Недостаточно средств\n"
        f"У тебя: {format_money(balance)}\n"
        f"Пытаешься потратить: {format_money(attempted_amount)}"
    )


def _response(
    reply_text: str,
    buttons: list[str] | None = None,
    remove_keyboard: bool = False,
) -> FinanceChatResponse:
    return FinanceChatResponse(
        reply_text=reply_text,
        buttons=buttons or [],
        remove_keyboard=remove_keyboard,
    )
