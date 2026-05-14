from types import TracebackType
from typing import Self

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.ports.uow import IUnitOfWork
from app.infrastructure.database.repositories.meal_repository import MealRepository
from app.infrastructure.database.repositories.product_repository import ProductRepository
from app.infrastructure.database.repositories.user_repository import UserRepository


class UnitOfWork(IUnitOfWork):
    """
    SQLAlchemy AsyncSession implementation of IUnitOfWork.

    Repositories are bound to a single session on context entry, guaranteeing
    atomicity. Only UnitOfWork commits or rolls back; repositories only flush.
    session.close() is always called in the finally block.
    """

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]):
        self.session_factory = session_factory

    async def __aenter__(self) -> Self:
        self.session: AsyncSession = self.session_factory()
        self.meals = MealRepository(self.session)
        self.users = UserRepository(self.session)
        self.products = ProductRepository(self.session)
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        try:
            if exc_type is not None:
                await self.rollback()
            else:
                try:
                    await self.commit()
                except Exception:
                    await self.rollback()
                    raise
        finally:
            await self.session.close()

    async def commit(self) -> None:
        await self.session.commit()

    async def rollback(self) -> None:
        await self.session.rollback()
