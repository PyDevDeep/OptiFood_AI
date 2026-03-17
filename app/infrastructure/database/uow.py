from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.infrastructure.database.repositories.meal_repository import MealRepository
from app.infrastructure.database.repositories.product_repository import (
    ProductRepository,
)
from app.infrastructure.database.repositories.user_repository import UserRepository


class UnitOfWork:
    """Керує транзакціями та інкапсулює доступ до бази даних."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]):
        self.session_factory = session_factory

    async def __aenter__(self):
        self.session = self.session_factory()
        # Ініціалізація репозиторіїв із прив'язкою до поточної сесії
        self.meals = MealRepository(self.session)
        self.users = UserRepository(self.session)
        self.products = ProductRepository(self.session)
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        try:
            if exc_type is not None:
                await self.rollback()
            else:
                try:
                    await self.commit()
                except Exception:
                    await self.rollback()
                    raise  # Прокидаємо помилку вище, щоб її зловив хендлер або Sentry
        finally:
            # ЦЕЙ РЯДОК ТЕПЕР ВИКОНАЄТЬСЯ ГАРАНТОВАНО ЗА БУДЬ-ЯКИХ УМОВ
            await self.session.close()

    async def commit(self):
        await self.session.commit()

    async def rollback(self):
        await self.session.rollback()
