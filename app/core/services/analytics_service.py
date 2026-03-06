from datetime import datetime, time
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database.models import Meal, User


class AnalyticsService:
    """Сервіс для розрахунку статистики та аналітики харчування."""

    @staticmethod
    async def get_daily_statistics(
        telegram_id: int, session: AsyncSession
    ) -> dict | None:
        """Збирає статистику користувача за поточний день."""
        user_stmt = select(User).where(User.telegram_id == telegram_id)
        user = (await session.execute(user_stmt)).scalar_one_or_none()

        if not user:
            return None

        user_tz = ZoneInfo(user.timezone)
        now_local = datetime.now(user_tz)

        start_of_day = datetime.combine(now_local.date(), time.min, tzinfo=user_tz)
        end_of_day = datetime.combine(now_local.date(), time.max, tzinfo=user_tz)

        meals_stmt = select(Meal).where(
            Meal.user_id == user.id, Meal.date >= start_of_day, Meal.date <= end_of_day
        )
        meals = (await session.execute(meals_stmt)).scalars().all()

        total_cal = sum(m.total_calories for m in meals)
        goal = user.daily_calorie_goal

        percent = min(int((total_cal / goal) * 100), 100) if goal > 0 else 0
        filled_blocks = int((percent / 100) * 10)
        progress_bar = "█" * filled_blocks + "░" * (10 - filled_blocks)

        return {
            "date_str": now_local.strftime("%d.%m.%Y"),
            "has_meals": bool(meals),
            "total_cal": round(total_cal, 1),
            "total_prot": round(sum(m.total_protein for m in meals), 1),
            "total_fat": round(sum(m.total_fat for m in meals), 1),
            "total_carb": round(sum(m.total_carbs for m in meals), 1),
            "goal": goal,
            "left_cal": max(0, goal - total_cal),
            "percent": percent,
            "progress_bar": progress_bar,
        }
