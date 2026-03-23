from types import TracebackType
from typing import Self

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.ports.uow import IUnitOfWork
from app.infrastructure.database.repositories.meal_repository import MealRepository
from app.infrastructure.database.repositories.product_repository import ProductRepository
from app.infrastructure.database.repositories.user_repository import UserRepository


class UnitOfWork(IUnitOfWork):
    """
    Конкретна реалізація порту IUnitOfWork на базі SQLAlchemy AsyncSession.

    Керує транзакціями та інкапсулює доступ до бази даних.
    Репозиторії ініціалізуються при вході в контекстний менеджер та
    прив'язуються до єдиної сесії — це гарантує атомарність всіх операцій
    в рамках одного UoW-блоку.

    Правила:
      - Репозиторії виконують лише flush, ніколи commit.
      - Commit/rollback — виключна відповідальність UoW.
      - session.close() викликається гарантовано у finally-блоці.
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
            # Виконується гарантовано за будь-яких умов
            await self.session.close()

    async def commit(self) -> None:
        await self.session.commit()

    async def rollback(self) -> None:
        await self.session.rollback()