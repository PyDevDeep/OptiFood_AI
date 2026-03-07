import re

from app.core.skills.text_normalizer import normalizer


class FoodParserPipeline:
    """
    Level 1 AI Pipeline: Багаторівневий конвеєр парсингу тексту.
    Замінює старий FastPreParser.
    """

    # Локалізовані одиниці виміру
    UNITS = {
        "uk": r"г|гр|грам|кг|мл|л|шт|штук",
        "en": r"g|gr|kg|ml|l|oz|lb|pcs|pc|piece",
    }

    PORTIONS = {
        "uk": r"скибка|шматок|чашка|миска|тарілка|стакан|склянка|ст\.л\.|ч\.л\.",
        "en": r"slice|cup|bowl|plate|glass|tbsp|tsp",
    }

    @classmethod
    def preprocess(cls, text: str) -> str | None:
        """Етап 1: Нормалізація та Spacing Fix."""
        if not text or not isinstance(text, str):
            return None

        text = text.lower().strip()
        text = text.replace(",", ".")

        # Spacing Fix: '250gchicken' -> '250 g chicken'
        # Використовуємо \p{L} (через regex модуль) або просто \w для літер,
        # щоб не хардкодити а-я. Тут залишаємо \w для сумісності з re.
        text = re.sub(r"(\d)([^\W\d_])", r"\1 \2", text)
        return text

    @classmethod
    def regex_parse(cls, text: str, locale: str = "uk") -> dict | None:
        """Етап 2: Основний Food Extractor."""
        # Відсіюємо складні запити (залишаємо для LLM)
        complex_words = [" і ", " та ", " з ", " + ", " and ", " with "]
        if len(re.findall(r"\d+(?:\.\d+)?", text)) > 1 or any(
            w in text for w in complex_words
        ):
            return None

        unit_pattern = cls.UNITS.get(locale, cls.UNITS["en"])
        portion_pattern = cls.PORTIONS.get(locale, cls.PORTIONS["en"])

        # Використовуємо re.VERBOSE для читабельності
        main_regex = rf"""
            ^
            (?P<quantity>\d+(?:\.\d+)?)   # Шукаємо число на початку
            \s*
            (?P<unit>{unit_pattern}|{portion_pattern})? # Одиниця або порція (опціонально)
            \s+
            (?P<food>.+)                  # Назва продукту (все інше)
            $
        """

        match = re.search(main_regex, text, re.VERBOSE | re.IGNORECASE)

        if match:
            try:
                amount = float(match.group("quantity"))
                raw_unit = match.group("unit")
                raw_food = match.group("food").strip()

                # Очищаємо назву їжі від зайвих символів
                clean_food = re.sub(r"[^\w\s]", "", raw_food).strip()
                if len(clean_food) < 2:
                    return None

                # Етап 3: Unit Inference
                unit = cls.unit_inference(amount, raw_unit, locale)

                # Етап 4: Fuzzy Matching (нормалізація слова)
                normalized_food = normalizer.normalize(clean_food, locale=locale)

                return {
                    "food_name": normalized_food,
                    "amount": amount,
                    "unit": unit,
                }
            except ValueError:
                return None

        return None

    @classmethod
    def unit_inference(cls, amount: float, raw_unit: str | None, locale: str) -> str:
        """Визначає кінцеву одиницю виміру для БД."""
        if not raw_unit:
            # Якщо одиниці немає: менше 15 - це штуки, більше - грами
            return "шт" if amount <= 15 else "г"

        raw_unit = raw_unit.lower()

        # Конвертація об'ємів/мас у стандарти БД
        if raw_unit in ["кг", "kg"]:
            return "г"  # Потребує множення amount * 1000 на рівні репозиторію
        if raw_unit in ["л", "l", "мл", "ml"]:
            return "мл"

        # Якщо це порція (slice, cup) - маркуємо як штуку, а вагу підтягнемо з БД
        portions = cls.PORTIONS.get(locale, "").split("|")
        if raw_unit in portions or raw_unit in ["шт", "штук", "pcs", "pc", "piece"]:
            return "шт"

        return "г"

    @classmethod
    def parse_simple_query(cls, text: str, locale: str = "uk") -> dict | None:
        """Головний метод конвеєра, який викликає Orchestrator."""
        processed_text = cls.preprocess(text)
        if not processed_text:
            return None
        return cls.regex_parse(processed_text, locale)
