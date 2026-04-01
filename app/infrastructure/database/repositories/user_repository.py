from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database.models import UserModel


class UserRepository:
    """Data access layer for the users table. Initialized via UnitOfWork; never commits."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_telegram_id(self, telegram_id: int) -> UserModel | None:
        stmt = select(UserModel).where(UserModel.telegram_id == telegram_id)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_by_username(self, username: str) -> UserModel | None:
        # Case-insensitive lookup: @OptiFood and @optifood are treated as the same user
        stmt = select(UserModel).where(
            func.lower(UserModel.username) == username.lower()
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def create(
        self,
        telegram_id: int,
        username: str | None,
        first_name: str | None,
        language_code: str | None,
    ) -> UserModel:
        user = UserModel(
            telegram_id=telegram_id,
            username=username,
            first_name=first_name,
            language_code=language_code,  # None = has not completed language onboarding
        )
        self.session.add(user)
        await self.session.flush()
        # asyncpg + SQLAlchemy 2.0: INSERT uses RETURNING — id and server_defaults come back
        # in one roundtrip; calling refresh() here would generate a redundant SELECT.
        return user