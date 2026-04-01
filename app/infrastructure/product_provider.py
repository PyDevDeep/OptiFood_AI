from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.ports.food_search import IProductProvider
from app.infrastructure.database.models import Product


class AsyncProductProvider(IProductProvider):
    """
    SQLAlchemy adapter for IProductProvider.

    Opens its own isolated session per read query — no external UoW or transaction context.
    Used by TextRecognitionPipeline during the fuzzy L2 fallback step.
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
