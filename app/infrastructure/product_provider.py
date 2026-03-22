from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.ports.food_search import IProductProvider
from app.infrastructure.database.models import Product


class AsyncProductProvider(IProductProvider):
    """
    Інфраструктурний адаптер порту IProductProvider.

    Відкриває ВЛАСНУ ізольовану сесію для одного SELECT-запиту.
    TextRecognitionPipeline викликає цей метод під час fuzzy L2-fallback —
    без будь-якого зовнішнього UoW або транзакційного контексту.

    Сесія живе рівно стільки, скільки потрібно для одного read-запиту,
    і закривається автоматично через async context manager.
    """

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]):
        self._session_factory = session_factory

    async def get_by_id(self, product_id: int) -> Optional[Product]:
        async with self._session_factory() as session:
            return await session.get(Product, product_id)

    async def get_by_barcode(self, barcode: str) -> Optional[Product]:
        async with self._session_factory() as session:
            stmt = select(Product).where(Product.barcode == barcode).limit(1)
            return (await session.execute(stmt)).scalar_one_or_none()
