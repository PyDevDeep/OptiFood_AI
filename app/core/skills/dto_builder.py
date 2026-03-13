from app.core.constants import MAX_BRAND_NAME_LENGTH, MAX_FOOD_NAME_LENGTH


class FoodItemMapper:
    """
    Ізольований мапер для трансформації зовнішніх даних (Cache, Vector DB)
    у стандартизований внутрішній DTO їжі.
    """

    @staticmethod
    def apply_parsed_amounts(items: list, parsed_data: dict | None) -> None:
        """Оновлює кількість та одиниці виміру IN-PLACE."""
        if not parsed_data:
            for item in items:
                # Встановлюємо безпечні дефолти, НЕ затираючи оригінальний grams_per_unit
                item.setdefault("amount", 100.0)
                item.setdefault("unit", "г")
            return

        for item in items:
            item["amount"] = parsed_data["amount"]
            item["unit"] = parsed_data["unit"]

            if parsed_data["unit"] in ["шт", "штук"] and float(item.get("grams_per_unit", 1.0)) <= 1.0:
                item["grams_per_unit"] = 100.0

    @staticmethod
    def convert_vector_to_item(vector_metadata: dict, parsed_data: dict | None) -> dict:
        """Мапить метадані Pinecone у DTO."""
        amount = parsed_data["amount"] if parsed_data else 100.0
        unit = parsed_data["unit"] if parsed_data else "г"

        grams_per_unit = 1.0
        if unit != "г":
            grams_per_unit = float(vector_metadata.get("default_weight", 100.0))
            if unit in ["шт", "штук"] and grams_per_unit <= 1.0:
                grams_per_unit = 100.0

        return {
            "name": vector_metadata.get("name", "Unknown"),
            "brand": vector_metadata.get("brand", "Vector DB"),
            "calories_per_100g": float(vector_metadata.get("calories_per_100g", 0)),
            "protein_per_100g": float(vector_metadata.get("protein_per_100g", 0)),
            "fat_per_100g": float(vector_metadata.get("fat_per_100g", 0)),
            "carbs_per_100g": float(vector_metadata.get("carbs_per_100g", 0)),
            "barcode": vector_metadata.get("barcode", ""),
            "amount": amount,
            "unit": unit,
            "grams_per_unit": grams_per_unit,
            "source": "vector_db",
        }

    @staticmethod
    def sanitize_llm_text(items: dict) -> dict:
        """Броня від галюцинацій та HTML-ін'єкцій."""
        name = items.get("name")
        brand = items.get("brand")

        if name and str(name).strip():
            items["name"] = str(name)[:MAX_FOOD_NAME_LENGTH].strip()
        else:
            items["name"] = None

        if brand and str(brand).strip():
            items["brand"] = str(brand)[:MAX_BRAND_NAME_LENGTH].strip()
        else:
            items["brand"] = None

        return items

    @staticmethod
    def map_openfoodfacts_data(barcode: str, raw_product: dict) -> dict:
        """Адаптер для зовнішнього API OpenFoodFacts. Ізолює вендорний JSON від ядра."""
        nutriments = raw_product.get("nutriments", {})
        default_weight = raw_product.get("product_quantity") or 100.0

        raw_name = (
            raw_product.get("product_name")
            or raw_product.get("product_name_en")
            or raw_product.get("generic_name")
        )

        brands_tags = raw_product.get("brands_tags")
        brand_from_tags = (
            brands_tags[0]
            if isinstance(brands_tags, list) and len(brands_tags) > 0
            else None
        )
        raw_brand = (
            raw_product.get("brands")
            or raw_product.get("brand_owner")
            or brand_from_tags
        )

        item = {
            "name": raw_name.strip() if raw_name else None,
            "brand": raw_brand.strip() if raw_brand else None,
            "barcode": barcode,
            "calories_per_100g": float(nutriments.get("energy-kcal_100g", 0.0)),
            "protein_per_100g": float(nutriments.get("proteins_100g", 0.0)),
            "fat_per_100g": float(nutriments.get("fat_100g", 0.0)),
            "carbs_per_100g": float(nutriments.get("carbohydrates_100g", 0.0)),
            "default_weight": float(default_weight),
            "source": "openfoodfacts",
        }

        # Використовуємо чистий мапер ТІЛЬКИ для санітизації тексту
        return FoodItemMapper.sanitize_llm_text(item)
