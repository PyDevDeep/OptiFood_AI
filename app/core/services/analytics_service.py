from datetime import datetime

from app.core.exceptions import DomainError


class AnalyticsService:
    """Бізнес-логіка аналітики. Жодного ORM."""

    @classmethod
    async def get_daily_statistics(cls, telegram_id: int) -> dict:
        from app.infrastructure.database.session import AsyncSessionLocal
        from app.infrastructure.database.uow import UnitOfWork

        async with UnitOfWork(AsyncSessionLocal) as uow:
            user = await uow.users.get_by_telegram_id(telegram_id)
            if not user:
                raise DomainError("user_not_found")

            goal = getattr(user, "daily_calorie_goal", 2000) or 2000
            today = datetime.now().date()
            totals = await uow.meals.get_daily_totals(user.id, today)

        has_meals = totals["cal"] > 0
        percent = int((totals["cal"] / goal) * 100) if goal > 0 else 0
        percent = min(percent, 100)
        left_cal = max(0, goal - totals["cal"])

        return {
            "has_meals": has_meals,
            "date_str": today.strftime("%d.%m.%Y"),
            "percent": percent,
            "total_cal": totals["cal"],
            "goal": goal,
            "left_cal": round(left_cal, 1),
            "total_prot": totals["prot"],
            "total_fat": totals["fat"],
            "total_carb": totals["carb"],
        }
