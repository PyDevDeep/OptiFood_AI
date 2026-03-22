from abc import ABC, abstractmethod
from typing import Optional

from app.schemas.food import FoodItemDTO


class IFoodCache(ABC):
    @abstractmethod
    async def get_cached_food(self, text: str) -> list[FoodItemDTO] | None: ...

    @abstractmethod
    async def set_cached_food(
        self, text: str, items: list[FoodItemDTO], is_negative: bool = False
    ) -> None: ...


class IFuzzyIndex(ABC):
    @abstractmethod
    def search(self, query: str) -> int | None: ...


class IProductProvider(ABC):
    """
    Порт для атомарного читання одного продукту за ID.
    Існує виключно для розриву залежності TextRecognitionPipeline від UoW.
    Реалізація самостійно керує ізольованою сесією БД.
    """

    @abstractmethod
    async def get_by_id(self, product_id: int) -> Optional[object]: ...

    @abstractmethod
    async def get_by_barcode(self, barcode: str) -> Optional[object]: ...


class IVectorStore(ABC):
    @abstractmethod
    async def search_food(self, query_embedding: list[float]) -> FoodItemDTO | None: ...

    @abstractmethod
    async def save_food_from_dto(
        self, search_query: str, embedding: list[float], item: FoodItemDTO
    ) -> bool: ...


class IExternalFoodClient(ABC):
    @abstractmethod
    async def fetch_product(
        self, barcode: str, locale: str = "en"
    ) -> FoodItemDTO | None: ...
