from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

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
        """Оновлює денну норму калорій. [cite: 111]"""
        user_stmt = select(User).where(User.telegram_id == telegram_id)
        user = (await session.execute(user_stmt)).scalar_one_or_none()

        if not user:
            return False

        user.daily_calorie_goal = goal
        await session.commit()
        return True
