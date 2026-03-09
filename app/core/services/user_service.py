from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.constants import MAX_CALORIE_GOAL, MIN_CALORIE_GOAL
from app.infrastructure.database.models import User


class UserService:
    """Ізольований сервіс для роботи з профілями користувачів."""

    @staticmethod
    async def get_or_create_user(
        telegram_id: int, session: AsyncSession
    ) -> tuple[User, bool]:
        """Повертає користувача або створює нового. [cite: 108-110]"""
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
        """Оновлює денну норму калорій із жорсткою доменною валідацією."""
        if not (MIN_CALORIE_GOAL <= goal <= MAX_CALORIE_GOAL):
            raise ValueError(
                f"Goal must be between {MIN_CALORIE_GOAL} and {MAX_CALORIE_GOAL}"
            )

        user_stmt = select(User).where(User.telegram_id == telegram_id)
        user = (await session.execute(user_stmt)).scalar_one_or_none()

        if not user:
            return False

        user.daily_calorie_goal = goal
        await session.commit()
        return True
