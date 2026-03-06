import re

from app.core.skills.text_normalizer import normalizer


class FastPreParser:
    """
    Level 1 AI Pipeline: Швидкий парсер на базі регулярних виразів.
    Запобігає потраплянню порожніх або некоректних даних у базу.
    """

    @staticmethod
    def parse_simple_query(text: str) -> dict | None:
        if not text or not isinstance(text, str):
            return None

        text = text.lower().strip()

        # 1. Відсіюємо складні запити та "сміття" [cite: 186-187]
        if len(re.findall(r"\d+(?:[.,]\d+)?", text)) > 1 or any(
            word in text for word in [" і ", " та ", ",", " з ", " + "]
        ):
            return None

        # 2. ПАТЕРН 1: Вага/Об'єм (цифра + одиниця) [cite: 187-188]
        weight_match = re.search(
            r"(\d+(?:[.,]\d+)?)\s*(г|гр|грам|г.|мл|л)(?![а-яїієґa-z])", text
        )
        if weight_match:
            try:
                amount = float(weight_match.group(1).replace(",", "."))
                unit = weight_match.group(2)

                # Конвертація літрів у мілілітри
                if unit == "л":
                    amount *= 1000
                    unit = "мл"
                else:
                    unit = "г"

                raw_name = text.replace(weight_match.group(0), "").strip()
                # Видаляємо всі спецсимволи, залишаємо літери та пробіли
                clean_name = re.sub(r"[^\w\s]", "", raw_name).strip()

                # ЗАХИСТ: якщо після видалення цифр назва порожня або занадто коротка
                if len(clean_name) < 2:
                    return None

                return {
                    "food_name": normalizer.normalize(clean_name),
                    "amount": amount,
                    "unit": unit,
                }
            except (ValueError, Exception):
                return None

        # 3. ПАТЕРН 2: Цифра на початку (шт/г) [cite: 189-191]
        piece_match = re.search(
            r"^(\d+(?:[.,]\d+)?)\s*(?:(шт\.|шт|штук)(?![а-яїієґa-z]))?\s*(.+)$", text
        )
        if piece_match:
            try:
                amount = float(piece_match.group(1).replace(",", "."))
                explicit_unit = piece_match.group(2)
                raw_name = piece_match.group(3).strip()
                clean_name = re.sub(r"[^\w\s]", "", raw_name).strip()

                if len(clean_name) < 2:
                    return None

                unit = "шт" if explicit_unit or amount <= 15 else "г"

                return {
                    "food_name": normalizer.normalize(clean_name),
                    "amount": amount,
                    "unit": unit,
                }
            except (ValueError, Exception):
                return None

        # 4. ПАТЕРН 3: Цифра в кінці [cite: 192-194]
        piece_match_end = re.search(
            r"^(.+?)\s+(\d+(?:[.,]\d+)?)\s*(?:(шт\.|шт|штук)(?![а-яїієґa-z]))?$", text
        )
        if piece_match_end:
            try:
                amount = float(piece_match_end.group(2).replace(",", "."))
                explicit_unit = piece_match_end.group(3)
                raw_name = piece_match_end.group(1).strip()
                clean_name = re.sub(r"[^\w\s]", "", raw_name).strip()

                if len(clean_name) < 2:
                    return None

                unit = "шт" if explicit_unit or amount <= 15 else "г"

                return {
                    "food_name": normalizer.normalize(clean_name),
                    "amount": amount,
                    "unit": unit,
                }
            except (ValueError, Exception):
                return None

        return None
