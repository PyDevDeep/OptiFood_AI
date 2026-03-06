import re

from app.core.skills.text_normalizer import normalizer


class FastPreParser:
    """
    Level 1 AI Pipeline: Швидкий парсер на базі регулярних виразів.
    Відділяє кількість (грами, мл, штуки) від назви продукту без використання LLM. [cite: 185-186]
    """

    @staticmethod
    def parse_simple_query(text: str) -> dict | None:
        """
        Аналізує текст. Якщо це простий запит (один продукт + вага), повертає структуровані дані.
        Якщо запит складний (кілька продуктів), повертає None для обробки через LLM. [cite: 186-187]
        """
        text = text.lower().strip()

        # Відсіюємо складні запити (кілька цифр або сполучники) [cite: 187]
        if len(re.findall(r"\d+(?:[.,]\d+)?", text)) > 1 or any(
            word in text for word in [" і ", " та ", ",", " з ", " + "]
        ):
            return None

        # ПАТЕРН 1: Вага/Об'єм (цифра + одиниця: 250г, 0.5 л, 300 мл)
        # (?![а-яїієґa-z]) — negative lookahead для захисту від "груша", "млинці" [cite: 188]
        weight_match = re.search(
            r"(\d+(?:[.,]\d+)?)\s*(г|гр|грам|г.|мл|л)(?![а-яїієґa-z])", text
        )
        if weight_match:
            try:
                amount = float(weight_match.group(1).replace(",", "."))
                # Якщо одиниця виміру "л" (літри), конвертуємо в мл
                unit = weight_match.group(2)
                if unit == "л":
                    amount *= 1000
                    unit = "мл"
                else:
                    unit = "г"

                raw_name = text.replace(weight_match.group(0), "").strip()
                clean_name = re.sub(r"[^\w\s]", "", raw_name).strip()

                if len(clean_name) < 2:
                    return None

                return {
                    "food_name": normalizer.normalize(clean_name),
                    "amount": amount,
                    "unit": unit,
                }
            except ValueError:
                return None

        # ПАТЕРН 2: Штуки або Грами (цифра НА ПОЧАТКУ: "2 яйця", "100 сиру") [cite: 189-191]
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

                # ЕВРИСТИКА: Якщо "шт" не вказано, цифра > 15 зазвичай означає грами [cite: 191]
                unit = "шт" if explicit_unit or amount <= 15 else "г"

                return {
                    "food_name": normalizer.normalize(clean_name),
                    "amount": amount,
                    "unit": unit,
                }
            except ValueError:
                return None

        # ПАТЕРН 3: Штуки або Грами (цифра В КІНЦІ: "яблуко 2", "банан 150") [cite: 192-194]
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
            except ValueError:
                return None

        return None
