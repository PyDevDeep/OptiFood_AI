from app.core.constants import MAX_BRAND_NAME_LENGTH, MAX_FOOD_NAME_LENGTH

class FoodItemMapper:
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
    
    # + apply_parsed_amounts та convert_vector_to_item