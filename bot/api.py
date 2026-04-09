from __future__ import annotations

from dataclasses import dataclass

import httpx


class BotApiError(RuntimeError):
    def __init__(self, user_message: str):
        super().__init__(user_message)
        self.user_message = user_message


@dataclass(slots=True)
class FinanceApiClient:
    base_url: str
    timeout: float = 15.0

    async def send_chat_message(
        self,
        telegram_user_id: int,
        text: str,
        *,
        force_category_review: bool = False,
    ) -> dict:
        return await self._request(
            "POST",
            "/finance/chat",
            json={
                "telegram_user_id": telegram_user_id,
                "text": text,
                "force_category_review": force_category_review,
            },
        )

    async def get_profile(self, telegram_user_id: int) -> dict:
        return await self._request(
            "GET",
            f"/finance/profile/{telegram_user_id}",
        )

    async def update_profile(self, telegram_user_id: int, **payload) -> dict:
        return await self._request(
            "PATCH",
            f"/finance/profile/{telegram_user_id}",
            json=payload,
        )

    async def get_mandatory_expenses(self, telegram_user_id: int) -> dict:
        return await self._request(
            "GET",
            f"/finance/profile/{telegram_user_id}/mandatory-expenses",
        )

    async def get_stats(self, telegram_user_id: int) -> dict:
        return await self._request(
            "GET",
            f"/finance/profile/{telegram_user_id}/stats",
        )

    async def get_goals(self, telegram_user_id: int) -> dict:
        return await self._request(
            "GET",
            f"/finance/profile/{telegram_user_id}/goals",
        )

    async def create_goal(
        self,
        telegram_user_id: int,
        title: str,
        target_amount: int,
        *,
        target_date: str | None = None,
        planned_monthly_amount: int | None = None,
        saving_day: int | None = None,
    ) -> dict:
        return await self._request(
            "POST",
            f"/finance/profile/{telegram_user_id}/goals",
            json={
                "title": title,
                "target_amount": target_amount,
                "target_date": target_date,
                "planned_monthly_amount": planned_monthly_amount,
                "saving_day": saving_day,
            },
        )

    async def update_goal(
        self,
        telegram_user_id: int,
        goal_id: int,
        **payload,
    ) -> dict:
        return await self._request(
            "PATCH",
            f"/finance/profile/{telegram_user_id}/goals/{goal_id}",
            json=payload,
        )

    async def delete_goal(self, telegram_user_id: int, goal_id: int) -> dict:
        return await self._request(
            "DELETE",
            f"/finance/profile/{telegram_user_id}/goals/{goal_id}",
        )

    async def contribute_to_goal(
        self,
        telegram_user_id: int,
        goal_id: int,
        amount: int,
        *,
        deduct_from_balance: bool = True,
    ) -> dict:
        return await self._request(
            "POST",
            f"/finance/profile/{telegram_user_id}/goals/{goal_id}/contributions",
            json={
                "amount": amount,
                "deduct_from_balance": deduct_from_balance,
            },
        )

    async def get_transactions(self, telegram_user_id: int) -> dict:
        return await self._request(
            "GET",
            f"/finance/profile/{telegram_user_id}/transactions",
        )

    async def update_last_transaction(
        self,
        telegram_user_id: int,
        **payload,
    ) -> dict:
        return await self._request(
            "PATCH",
            f"/finance/profile/{telegram_user_id}/transactions/last",
            json=payload,
        )

    async def add_mandatory_expense(
        self,
        telegram_user_id: int,
        title: str,
        monthly_amount: int,
        billing_day: int,
    ) -> dict:
        return await self._request(
            "POST",
            f"/finance/profile/{telegram_user_id}/mandatory-expenses",
            json={
                "title": title,
                "monthly_amount": monthly_amount,
                "billing_day": billing_day,
            },
        )

    async def update_mandatory_expense(
        self,
        telegram_user_id: int,
        expense_id: int,
        **payload,
    ) -> dict:
        return await self._request(
            "PATCH",
            f"/finance/profile/{telegram_user_id}/mandatory-expenses/{expense_id}",
            json=payload,
        )

    async def delete_mandatory_expense(self, telegram_user_id: int, expense_id: int) -> dict:
        return await self._request(
            "DELETE",
            f"/finance/profile/{telegram_user_id}/mandatory-expenses/{expense_id}",
        )

    async def clear_mandatory_expenses(self, telegram_user_id: int) -> dict:
        return await self._request(
            "DELETE",
            f"/finance/profile/{telegram_user_id}/mandatory-expenses",
        )

    async def reset_all(self, telegram_user_id: int) -> dict:
        return await self._request(
            "POST",
            f"/finance/profile/{telegram_user_id}/reset-all",
        )

    async def dispatch_reminders(self) -> dict:
        return await self._request(
            "POST",
            "/finance/reminders/dispatch",
        )

    async def _request(self, method: str, path: str, **kwargs) -> dict:
        try:
            async with httpx.AsyncClient(
                base_url=self.base_url,
                timeout=self.timeout,
            ) as client:
                response = await client.request(method, path, **kwargs)
                response.raise_for_status()
                return response.json()
        except httpx.HTTPStatusError as exc:
            message = "Не удалось выполнить действие."
            try:
                payload = exc.response.json()
            except ValueError:
                payload = {}

            if isinstance(payload, dict):
                detail = payload.get("detail") or payload.get("message")
                if isinstance(detail, str) and detail.strip():
                    message = detail

            raise BotApiError(message) from exc
        except httpx.HTTPError as exc:
            raise BotApiError("Сейчас backend недоступен. Попробуй еще раз через минуту.") from exc
