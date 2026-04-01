from sqlalchemy import desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.infrastructure.database.models import MealItem, Product
from app.schemas.food import FoodItemDTO


class ProductRepository:
    """Data access layer for the products table. Initialized via UnitOfWork; never commits."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def find_product_by_name(self, food_name: str) -> Product | None:
        stmt = select(Product).where(Product.name == food_name).limit(1)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_real_product_by_barcode(self, barcode: str) -> Product | None:
        stmt = select(Product).where(Product.barcode == barcode).limit(1)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_product_by_id(self, product_id: int) -> Product | None:
        return await self.session.get(Product, product_id)

    async def get_top_products_for_cache(
        self, limit: int = 10000
    ) -> list[tuple[int, str]]:
        stmt = (
            select(Product.id, Product.name)
            .outerjoin(MealItem, Product.id == MealItem.product_id)
            .group_by(Product.id, Product.name)
            .order_by(desc(func.count(MealItem.id)))
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return [(row.id, row.name) for row in result.all()]

    async def get_or_create_bulk(
        self, items_data: list[FoodItemDTO]
    ) -> dict[str, Product]:
        """Find existing products or create new ones from the given DTOs."""
        if not items_data:
            return {}

        barcodes = {item.barcode for item in items_data if item.barcode}
        names = {item.name for item in items_data if item.name}

        existing_products: dict[str, Product] = {}
        conditions: list[ColumnElement[bool]] = []
        if barcodes:
            conditions.append(Product.barcode.in_(barcodes))
        if names:
            conditions.append(Product.name.in_(names))

        if conditions:
            stmt = select(Product).where(or_(*conditions))
            for prod in (await self.session.execute(stmt)).scalars().all():
                if prod.barcode:
                    existing_products[f"bc_{prod.barcode}"] = prod
                existing_products[f"nm_{prod.name}"] = prod

        for item in items_data:
            key = f"bc_{item.barcode}" if item.barcode else f"nm_{item.name}"
            if key not in existing_products:
                new_prod = Product(
                    name=item.name,
                    brand=item.brand or "AI",
                    barcode=item.barcode,
                    calories_per_100g=item.calories_per_100g,
                    protein_per_100g=item.protein_per_100g,
                    fat_per_100g=item.fat_per_100g,
                    carbs_per_100g=item.carbs_per_100g,
                    fiber_per_100g=item.fiber_per_100g,
                    alcohol_per_100g=item.alcohol_per_100g,
                    source=item.source or "ai",
                    default_weight=item.grams_per_unit or 100.0,
                    confidence_score=1.0,
                )
                self.session.add(new_prod)
                existing_products[key] = new_prod

        await self.session.flush()
        return existing_products
