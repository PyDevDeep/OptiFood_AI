from datetime import datetime, time
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database.models import Meal, User


class UserService:
    """
    Ізольований сервіс для роботи з користувачами та їх базовою статистикою.
    Виступає посередником між Telegram-хендлерами та базою даних.
    """

    @staticmethod
    async def get_or_create_user(
        telegram_id: int, session: AsyncSession
    ) -> tuple[User, bool]:
        """Повертає користувача або створює нового. Повертає (User, is_new)."""
        result = await session.execute(
            select(User).where(User.telegram_id == telegram_id)
        )
        user = result.scalar_one_or_none()

        if user:
            return user, False

        user = User(telegram_id=telegram_id)
        session.add(user)
        await session.commit()
        return user, True

    @staticmethod
    async def update_calorie_goal(
        telegram_id: int, goal: int, session: AsyncSession
    ) -> bool:
        """Оновлює денну норму калорій. Повертає True у разі успіху."""
        user_stmt = select(User).where(User.telegram_id == telegram_id)
        user = (await session.execute(user_stmt)).scalar_one_or_none()

        if not user:
            return False

        user.daily_calorie_goal = goal
        await session.commit()
        return True

    @staticmethod
    async def get_daily_statistics(
        telegram_id: int, session: AsyncSession
    ) -> dict | None:
        """Збирає статистику користувача за поточний день."""
        user_stmt = select(User).where(User.telegram_id == telegram_id)
        user = (await session.execute(user_stmt)).scalar_one_or_none()

        if not user:
            return None

        # Логіка таймзон тепер прихована в сервісі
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
