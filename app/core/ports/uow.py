from __future__ import annotations

from abc import ABC, abstractmethod
from types import TracebackType
from typing import TYPE_CHECKING
from typing import Self

if TYPE_CHECKING:
    from app.infrastructure.database.repositories.meal_repository import MealRepository
    from app.infrastructure.database.repositories.product_repository import ProductRepository
    from app.infrastructure.database.repositories.user_repository import UserRepository


class IUnitOfWork(ABC):
    """
    Абстрактний порт для патерну Unit of Work.

    Визначає контракт транзакційного контексту для Application шару.
    Конкретна реалізація (UnitOfWork) знаходиться в infrastructure/database/uow.py.

    Завдяки цьому порту:
      - Application Services залежать від абстракції, а не від SQLAlchemy/asyncpg.
      - UoW можна замінити мок-об'єктом у юніт-тестах без підняття БД.
      - Заміна SQLAlchemy на будь-який інший ORM не зачіпає жодного рядка в core/.
    """

    # Репозиторії оголошені як атрибути для підтримки автодоповнення в IDE.
    # Конкретний тип вказано через TYPE_CHECKING — немає circular import у runtime.
    meals: "MealRepository"
    users: "UserRepository"
    products: "ProductRepository"

    @abstractmethod
    async def __aenter__(self) -> Self: ...

    @abstractmethod
    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None: ...

    @abstractmethod
    async def commit(self) -> None: ...

    @abstractmethod
    async def rollback(self) -> None: ...