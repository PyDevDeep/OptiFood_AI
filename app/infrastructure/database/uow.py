from app.infrastructure.database.session import AsyncSessionLocal
from app.infrastructure.database.repositories.meal_repository import MealRepository
from app.infrastructure.database.repositories.user_repository import UserRepository

class UnitOfWork:
    """Керує транзакціями та інкапсулює доступ до бази даних."""
    def __init__(self):
        self.session_factory = AsyncSessionLocal

    async def __aenter__(self):
        self.session = self.session_factory()
        # Ініціалізація репозиторіїв із прив'язкою до поточної сесії
        self.meals = MealRepository(self.session)
        self.users = UserRepository(self.session) 
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if exc_type:
            await self.rollback()
        else:
            await self.commit()
        await self.session.close()

    async def commit(self):
        await self.session.commit()

    async def rollback(self):
        await self.session.rollback()