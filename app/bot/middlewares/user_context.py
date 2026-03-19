from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject
from aiogram.types import User as TgUser

from app.core.services.nutrition_service import MealService
from app.infrastructure.database.session import AsyncSessionLocal
from app.infrastructure.database.uow import UnitOfWork


class UserContextMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:

        # Aiogram завжди кладе об'єкт відправника у data["event_from_user"]
        # для будь-якого типу апдейту (Message, CallbackQuery тощо)
        tg_user: TgUser | None = data.get("event_from_user")

        if not tg_user:
            return await handler(event, data)

        async with UnitOfWork(AsyncSessionLocal) as uow:
            # Використовуємо існуючі методи твого UserRepository
            user = await uow.users.get_by_telegram_id(tg_user.id)

            if not user:
                user = await uow.users.create(
                    telegram_id=tg_user.id,
                    username=tg_user.username,
                    first_name=tg_user.first_name,
                    language_code=tg_user.language_code,
                )

            # Прокидаємо юзера та готовий сервіс у словник data
            data["user"] = user
            data["uow"] = uow
            data["meal_service"] = MealService(uow)

            return await handler(event, data)
