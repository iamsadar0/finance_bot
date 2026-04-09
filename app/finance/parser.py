from __future__ import annotations

from dataclasses import dataclass
import re


AMOUNT_PATTERN = re.compile(r"^(?P<sign>[+-]?)(?P<amount>\d+(?:[.,]\d+)?)$")

EXPENSE_CATEGORIES = {
    "еда": "Еда",
    "продукты": "Еда",
    "бургер": "Еда",
    "бургеры": "Еда",
    "кофе": "Еда",
    "ресторан": "Еда",
    "шаурма": "Еда",
    "транспорт": "Транспорт",
    "такси": "Транспорт",
    "автобус": "Транспорт",
    "метро": "Транспорт",
    "бензин": "Транспорт",
    "дом": "Дом",
    "аренда": "Дом",
    "коммуналка": "Дом",
    "здоровье": "Здоровье",
    "аптека": "Здоровье",
    "развлечения": "Развлечения",
    "отдых": "Развлечения",
    "связь": "Связь",
    "другое": "Прочее",
    "прочее": "Прочее",
}

INCOME_CATEGORIES = {
    "зарплата": "Зарплата",
    "аванс": "Зарплата",
    "премия": "Премия",
    "фриланс": "Фриланс",
    "кэшбэк": "Кэшбэк",
    "подарок": "Подарок",
    "доход": "Доход",
}

DEFAULT_CATEGORY_BUTTONS = [
    "Еда",
    "Транспорт",
    "Дом",
    "Здоровье",
    "Развлечения",
    "Прочее",
]


@dataclass
class ParsedMessage:
    direction: str | None = None
    amount: int | None = None
    category: str | None = None
    note: str | None = None
    needs_direction: bool = False
    needs_category_for: str | None = None
    error: str | None = None


def parse_amount(raw_value: str) -> int | None:
    match = AMOUNT_PATTERN.match(raw_value.strip())
    if match is None:
        return None

    amount = float(match.group("amount").replace(",", "."))
    normalized_amount = int(round(amount))
    if normalized_amount <= 0:
        return None
    return normalized_amount


def split_message_lines(text: str) -> list[str]:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    return [line.strip() for line in normalized.split("\n") if line.strip()]


def parse_transaction_message(
    text: str,
    known_expense_aliases: dict[str, str] | None = None,
    force_expense_category_review: bool = False,
) -> ParsedMessage:
    lines = split_message_lines(text)
    if len(lines) > 1:
        return ParsedMessage(error="multiline")

    cleaned_text = " ".join((lines[0] if lines else "").replace("₽", " ").split())
    if not cleaned_text:
        return ParsedMessage(error="empty")

    tokens = cleaned_text.split()
    if AMOUNT_PATTERN.match(tokens[0]) is None:
        return _parse_word_first_message(
            tokens=tokens,
            known_expense_aliases=known_expense_aliases or {},
            force_expense_category_review=force_expense_category_review,
        )

    amount_match = AMOUNT_PATTERN.match(tokens[0])
    amount = parse_amount(tokens[0])
    if amount is None:
        return ParsedMessage(error="invalid_amount")

    sign = amount_match.group("sign")
    tail = tokens[1:]

    if sign == "+":
        direction = "income"
    elif sign == "-":
        direction = "expense"
    elif tail and normalize_answer(tail[0]) in INCOME_CATEGORIES:
        direction = "income"
    elif tail:
        direction = "expense"
    else:
        direction = None

    if direction is None:
        return ParsedMessage(amount=amount, needs_direction=True)

    if not tail:
        default_category = "Доход" if direction == "income" else "Прочее"
        return ParsedMessage(
            direction=direction,
            amount=amount,
            category=default_category,
        )

    if direction == "income":
        return _parse_income_tail(amount=amount, tail=tail)

    return _parse_expense_tail(
        amount=amount,
        tail=tail,
        known_expense_aliases=known_expense_aliases or {},
        force_category_review=force_expense_category_review,
    )


def normalize_answer(text: str) -> str:
    return " ".join(text.strip().lower().split())


def _parse_income_tail(amount: int, tail: list[str]) -> ParsedMessage:
    first_word = normalize_answer(tail[0])
    category = INCOME_CATEGORIES.get(first_word)
    if len(tail) == 1:
        return ParsedMessage(
            direction="income",
            amount=amount,
            category=category or tail[0].capitalize(),
        )

    return ParsedMessage(
        direction="income",
        amount=amount,
        category=category or tail[0].capitalize(),
        note=" ".join(tail[1:]),
    )


def _parse_expense_tail(
    amount: int,
    tail: list[str],
    known_expense_aliases: dict[str, str],
    force_category_review: bool = False,
) -> ParsedMessage:
    first_word = normalize_answer(tail[0])
    if len(tail) >= 2:
        category = EXPENSE_CATEGORIES.get(first_word, tail[0].capitalize())
        return ParsedMessage(
            direction="expense",
            amount=amount,
            category=category,
            note=" ".join(tail[1:]),
        )

    if force_category_review:
        return ParsedMessage(
            direction="expense",
            amount=amount,
            needs_category_for=tail[0],
        )

    if first_word in EXPENSE_CATEGORIES:
        return ParsedMessage(
            direction="expense",
            amount=amount,
            category=EXPENSE_CATEGORIES[first_word],
        )

    if first_word in known_expense_aliases:
        return ParsedMessage(
            direction="expense",
            amount=amount,
            category=known_expense_aliases[first_word],
            note=tail[0],
        )

    return ParsedMessage(
        direction="expense",
        amount=amount,
        needs_category_for=tail[0],
    )


def _parse_word_first_message(
    tokens: list[str],
    known_expense_aliases: dict[str, str],
    force_expense_category_review: bool = False,
) -> ParsedMessage:
    if len(tokens) < 2:
        return ParsedMessage(error="unknown_format")

    amount = parse_amount(tokens[-1])
    if amount is None:
        return ParsedMessage(error="unknown_format")

    head = tokens[:-1]
    first_word = normalize_answer(head[0])

    if first_word in INCOME_CATEGORIES or first_word in {"доход", "зарплата"}:
        category = INCOME_CATEGORIES.get(first_word, head[0].capitalize())
        note = " ".join(head[1:]) or None
        return ParsedMessage(
            direction="income",
            amount=amount,
            category=category,
            note=note,
        )

    if len(head) == 1 and force_expense_category_review:
        return ParsedMessage(
            direction="expense",
            amount=amount,
            needs_category_for=head[0],
        )

    if first_word in EXPENSE_CATEGORIES:
        category = EXPENSE_CATEGORIES[first_word]
        note = " ".join(head[1:]) or None
        return ParsedMessage(
            direction="expense",
            amount=amount,
            category=category,
            note=note,
        )

    if first_word in known_expense_aliases:
        return ParsedMessage(
            direction="expense",
            amount=amount,
            category=known_expense_aliases[first_word],
            note=" ".join(head),
        )

    return ParsedMessage(
        direction="expense",
        amount=amount,
        needs_category_for=" ".join(head),
    )
