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
                item["amount"] = 100.0
                item["unit"] = "г"
                item["grams_per_unit"] = 1.0
            return

        for item in items:
            item["amount"] = parsed_data["amount"]
            item["unit"] = parsed_data["unit"]

            # Бізнес-правило нормалізації порцій
            if (
                parsed_data["unit"] == "шт"
                and float(item.get("grams_per_unit", 1.0)) <= 1.0
            ):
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
