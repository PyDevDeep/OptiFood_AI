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

        # Відсіюємо складні запити (кілька продуктів або переліки)
        if len(re.findall(r"\d+(?:[.,]\d+)?", text)) > 1 or any(
            word in text for word in [" і ", " та ", ",", " з "]
        ):
            return None

        # ПАТЕРН 1: Грами та мілілітри
        # (?![а-яїієґa-z]) гарантує, що після "г" або "мл" не йде інша літера (захист для "груша", "млинці")
        weight_match = re.search(
            r"(\d+(?:[.,]\d+)?)\s*(г|гр|грам|мл)(?![а-яїієґa-z])", text
        )
        if weight_match:
            amount = float(weight_match.group(1).replace(",", "."))
            raw_name = text.replace(weight_match.group(0), "").strip()
            clean_name = re.sub(r"[^\w\s]", "", raw_name).strip()

            if len(clean_name) < 2:
                return None

            normalized_name = normalizer.normalize(clean_name)
            return {"food_name": normalized_name, "amount": amount, "unit": "г"}

        # ПАТЕРН 2: Штуки (цифра НА ПОЧАТКУ)
        # (?: ... )? означає, що слово "шт" опціональне. Якщо воно є, то після нього не має бути літер (захист для "штрудель")
        piece_match = re.search(
            r"^(\d+(?:[.,]\d+)?)\s*(?:(шт\.|шт|штук)(?![а-яїієґa-z]))?\s*(.+)$", text
        )
        if piece_match:
            amount = float(piece_match.group(1).replace(",", "."))
            raw_name = piece_match.group(3).strip()
            clean_name = re.sub(r"[^\w\s]", "", raw_name).strip()

            if len(clean_name) < 2:
                return None

            normalized_name = normalizer.normalize(clean_name)
            return {"food_name": normalized_name, "amount": amount, "unit": "шт"}

        # ПАТЕРН 3: Штуки (цифра В КІНЦІ)
        piece_match_end = re.search(
            r"^(.+?)\s+(\d+(?:[.,]\d+)?)\s*(?:(шт\.|шт|штук)(?![а-яїієґa-z]))?$", text
        )
        if piece_match_end:
            amount = float(piece_match_end.group(2).replace(",", "."))
            raw_name = piece_match_end.group(1).strip()
            clean_name = re.sub(r"[^\w\s]", "", raw_name).strip()

            if len(clean_name) < 2:
                return None

            normalized_name = normalizer.normalize(clean_name)
            return {"food_name": normalized_name, "amount": amount, "unit": "шт"}

        return None
