from typing import Any, Awaitable, Callable, Dict
from typing import Protocol, runtime_checkable

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject
from aiogram.types import User as TgUser

from app.core.ports.uow import IUnitOfWork
from app.schemas.user import UserDTO


@runtime_checkable
class UoWFactory(Protocol):
    """
    Protocol для фабрики UoW замість Callable[[], IUnitOfWork].

    Причина: Pylance не може narrowing-ити partial[UnitOfWork] до
    Callable[[], IUnitOfWork] навіть коли UnitOfWork(IUnitOfWork).
    Protocol зі structural subtyping вирішує це без зміни runtime-поведінки:
    будь-який callable що повертає IUnitOfWork — валідний UoWFactory.
    """
    def __call__(self) -> IUnitOfWork: ...


# Тип фабрики сервісу: приймає uow (IUnitOfWork), повертає екземпляр сервісу
ServiceFactory = Callable[[IUnitOfWork], Any]


class UserContextMiddleware(BaseMiddleware):
    """
    Реєструє або дістає користувача з БД та інжектує UserDTO і сервіси в data.

    FIX: замість прямого імпорту конкретного UnitOfWork з Infrastructure,
    middleware отримує uow_factory через конструктор — залежність від абстракції.

    Переваги:
      - Presentation шар більше не знає про SQLAlchemy/asyncpg.
      - У тестах uow_factory можна підмінити мок-фабрикою без підняття БД.
      - Додавання нового сервісу — один рядок у Composition Root (main.py).
        Middleware не змінюється.

    Composition Root (main.py) передає:
      uow_factory = partial(UnitOfWork, AsyncSessionLocal)
    """

    def __init__(
        self,
        uow_factory: UoWFactory,
        service_registry: Dict[str, ServiceFactory],
    ):
        self.uow_factory = uow_factory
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

        async with self.uow_factory() as uow:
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

            # Інжектуємо всі сервіси через registry — Middleware не знає їх класів
            # ВАЖЛИВО: uow навмисно НЕ передається в data.
            # Хендлери (Presentation) взаємодіють з бізнес-логікою виключно через
            # Application Services. Прямий доступ до UoW з хендлерів порушує
            # інкапсуляцію та провокує обхід сервісного шару.
            for key, factory in self.service_registry.items():
                data[key] = factory(uow)

            return await handler(event, data)
