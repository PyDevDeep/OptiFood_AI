from collections.abc import Awaitable, Callable
from typing import Any, Protocol, runtime_checkable

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject
from aiogram.types import User as TgUser

from app.core.ports.uow import IUnitOfWork
from app.schemas.user import UserDTO


@runtime_checkable
class UoWFactory(Protocol):
    """
    Protocol for the UoW factory instead of Callable[[], IUnitOfWork].

    Rationale: Pylance cannot narrow partial[UnitOfWork] to
    Callable[[], IUnitOfWork] even when UnitOfWork implements IUnitOfWork.
    Structural subtyping via Protocol solves this without changing runtime behavior:
    any callable returning IUnitOfWork is a valid UoWFactory.
    """

    def __call__(self) -> IUnitOfWork: ...


# Service factory type: accepts a UoW instance and returns a service instance
ServiceFactory = Callable[[IUnitOfWork], Any]


class UserContextMiddleware(BaseMiddleware):
    """
    Fetch or create the user in the DB and inject UserDTO and services into data.

    The middleware receives uow_factory via its constructor (dependency on an
    abstraction), so the presentation layer has no knowledge of SQLAlchemy/asyncpg.
    Adding a new service requires only one line in the Composition Root (main.py).

    Composition Root passes:
      uow_factory = partial(UnitOfWork, AsyncSessionLocal)
    """

    def __init__(
        self,
        uow_factory: UoWFactory,
        service_registry: dict[str, ServiceFactory],
    ):
        self.uow_factory = uow_factory
        self.service_registry = service_registry

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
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
                    language_code=None,  # Intentionally ignore tg_user.language_code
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

            for key, factory in self.service_registry.items():
                data[key] = factory(uow)

            return await handler(event, data)
