import re

from app.core.skills.text_normalizer import normalizer


class FastPreParser:
    """
    Level 1 AI Pipeline: Швидкий парсер на базі регулярних виразів.
    Відділяє грами та штуки від назви продукту.
    """

    @staticmethod
    def parse_simple_query(text: str) -> dict | None:
        text = text.lower().strip()

        # Відсіюємо складні запити
        if len(re.findall(r"\d+(?:[.,]\d+)?", text)) > 1 or any(
            word in text for word in [" і ", " та ", ",", " з "]
        ):
            return None

        # ПАТЕРН 1: Грами та мілілітри
        weight_match = re.search(r"(\d+(?:[.,]\d+)?)\s*(г|гр|грам|мл)", text)
        if weight_match:
            amount = float(weight_match.group(1).replace(",", "."))
            raw_name = text.replace(weight_match.group(0), "").strip()
            clean_name = re.sub(r"[^\w\s]", "", raw_name).strip()

            if len(clean_name) < 2:
                return None

            # ДОДАНО: Лематизація назви
            normalized_name = normalizer.normalize(clean_name)
            return {"food_name": normalized_name, "amount": amount, "unit": "г"}

        # ПАТЕРН 2: Штуки
        piece_match = re.search(r"^(\d+(?:[.,]\d+)?)\s*(шт\.|шт|штук)?\s*(.+)$", text)
        if piece_match:
            amount = float(piece_match.group(1).replace(",", "."))
            raw_name = piece_match.group(3).strip()
            clean_name = re.sub(r"[^\w\s]", "", raw_name).strip()

            if len(clean_name) < 2:
                return None

            # ДОДАНО: Лематизація назви
            normalized_name = normalizer.normalize(clean_name)
            return {"food_name": normalized_name, "amount": amount, "unit": "шт"}

        return None
