from typing import Callable, Dict, Any, Awaitable
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database.session import AsyncSessionLocal

class DbSessionMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        # Відкриваємо нову сесію для поточного апдейту
        async with AsyncSessionLocal() as session:
            # Передаємо сесію у словник data, щоб вона стала доступною в хендлерах як аргумент `session`
            data["session"] = session
            
            # Передаємо управління далі (іншим middleware або самому хендлеру)
            result = await handler(event, data)
            
            return result