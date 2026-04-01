from abc import ABC, abstractmethod
from typing import Optional

from app.schemas.food import FoodItemDTO


class IFoodCache(ABC):
    """Abstract cache for recognized food item lists."""

    @abstractmethod
    async def get_cached_food(self, text: str) -> list[FoodItemDTO] | None:
        """Return cached items for the given text key, or None if absent."""
        ...

    @abstractmethod
    async def set_cached_food(
        self, text: str, items: list[FoodItemDTO], is_negative: bool = False
    ) -> None:
        """Store items under the given text key; mark as negative cache entry if specified."""
        ...


class IFuzzyIndex(ABC):
    """Abstract fuzzy search index over product names."""

    @abstractmethod
    def search(self, query: str) -> int | None:
        """Return the best-matching product ID, or None if below threshold."""
        ...


class IProductProvider(ABC):
    """
    Port for reading a single product by ID or barcode.

    Exists solely to break TextRecognitionPipeline's dependency on UoW.
    Implementations manage their own isolated DB session.
    """

    @abstractmethod
    async def get_by_id(self, product_id: int) -> Optional[object]:
        """Fetch a product by its primary key."""
        ...

    @abstractmethod
    async def get_by_barcode(self, barcode: str) -> Optional[object]:
        """Fetch a product by barcode string."""
        ...


class IVectorStore(ABC):
    """Abstract vector store for semantic food search."""

    @abstractmethod
    async def search_food(self, query_embedding: list[float]) -> FoodItemDTO | None:
        """Return the best-matching food item for the given embedding, or None."""
        ...

    @abstractmethod
    async def save_food_from_dto(
        self, search_query: str, embedding: list[float], item: FoodItemDTO
    ) -> bool:
        """Index the item under the given query and embedding. Return True on success."""
        ...


class IExternalFoodClient(ABC):
    """Abstract client for fetching product data from an external source."""

    @abstractmethod
    async def fetch_product(
        self, barcode: str, locale: str = "en"
    ) -> FoodItemDTO | None:
        """Fetch product data by barcode; return None if not found."""
        ...
