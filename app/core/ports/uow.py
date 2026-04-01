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
    Abstract port for the Unit of Work pattern.

    Defines the transactional context contract for the Application layer.
    Concrete implementation (UnitOfWork) lives in infrastructure/database/uow.py.

    Benefits:
      - Application services depend on this abstraction, not on SQLAlchemy/asyncpg.
      - Can be replaced with a mock in unit tests without starting a real DB.
      - Swapping SQLAlchemy for another ORM requires no changes in core/.
    """

    # Repositories declared as attributes for IDE autocomplete support.
    # Concrete types are specified under TYPE_CHECKING to avoid circular imports at runtime.
    meals: "MealRepository"
    users: "UserRepository"
    products: "ProductRepository"

    @abstractmethod
    async def __aenter__(self) -> Self:
        """Enter the transactional context."""
        ...

    @abstractmethod
    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        """Exit the transactional context, rolling back on exception."""
        ...

    @abstractmethod
    async def commit(self) -> None:
        """Commit the current transaction."""
        ...

    @abstractmethod
    async def rollback(self) -> None:
        """Roll back the current transaction."""
        ...