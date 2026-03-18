from sqlalchemy import desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database.models import MealItem, Product


class ProductRepository:
    """Ізольований доступ до таблиці products. Ініціалізується через UoW."""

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

    async def get_or_create_bulk(self, items_data: list[dict]) -> dict[str, Product]:
        """Знаходить існуючі продукти або створює нові. Приймає list of dicts."""
        if not items_data:
            return {}

        barcodes = {item.get("barcode") for item in items_data if item.get("barcode")}
        names = {item.get("name") for item in items_data if item.get("name")}

        existing_products = {}
        conditions = []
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
            key = (
                f"bc_{item.get('barcode')}"
                if item.get("barcode")
                else f"nm_{item.get('name')}"
            )
            if key not in existing_products:
                new_prod = Product(
                    name=item["name"],
                    brand=item.get("brand") or "AI",
                    barcode=item.get("barcode"),
                    calories_per_100g=item["calories_per_100g"],
                    protein_per_100g=item["protein_per_100g"],
                    fat_per_100g=item["fat_per_100g"],
                    carbs_per_100g=item["carbs_per_100g"],
                    source=item.get("source", "ai"),
                    default_weight=item.get("grams_per_unit", 100.0),
                    confidence_score=1.0,
                )
                self.session.add(new_prod)
                existing_products[f"nm_{item['name']}"] = new_prod

        await self.session.flush()
        return existing_products
