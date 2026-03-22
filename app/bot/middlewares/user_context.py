from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject
from aiogram.types import User as TgUser
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.infrastructure.database.uow import UnitOfWork
from app.schemas.user import UserDTO

# Тип фабрики сервісу: приймає uow, повертає екземпляр сервісу
ServiceFactory = Callable[[Any], Any]


class UserContextMiddleware(BaseMiddleware):
    """
    Реєструє або дістає користувача з БД та інжектує UserDTO і сервіси в data.

    Повністю відв'язаний від конкретних реалізацій:
    - session_factory: не знає про AsyncSessionLocal
    - service_registry: не знає про MealService / UserService / AnalyticsService

    Додавання нового сервісу — лише один рядок у Composition Root (main.py).
    Middleware не змінюється ніколи.
    """

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        service_registry: Dict[str, ServiceFactory],
    ):
        self.session_factory = session_factory
        self.service_registry = service_registry

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        tg_user: TgUser | None = data.get("event_from_user")

        if not tg_user:
            return await handler(event, data)

        async with UnitOfWork(self.session_factory) as uow:
            user = await uow.users.get_by_telegram_id(tg_user.id)

            if not user:
                user = await uow.users.create(
                    telegram_id=tg_user.id,
                    username=tg_user.username,
                    first_name=tg_user.first_name,
                    language_code=tg_user.language_code,
                )

            user_dto = UserDTO(
                id=user.id,
                telegram_id=user.telegram_id,
                timezone=user.timezone,
                language_code=user.language_code,
                daily_calorie_goal=user.daily_calorie_goal,
                is_premium=user.is_premium,
            )

            data["user"] = user_dto
            data["uow"] = uow

            # Інжектуємо всі сервіси через registry — Middleware не знає їх класів
            for key, factory in self.service_registry.items():
                data[key] = factory(uow)

            return await handler(event, data)
