import re

from app.config import settings
from app.core.constants import (
    COMPLEX_WORDS,
    CONVERSION_TO_STANDARD_UNITS,
    FALLBACK_KEYWORDS,
    PARSER_PORTIONS,
    PARSER_UNITS,
    UNIT_MAPPINGS,
)
from app.core.exceptions import DomainError
from app.core.skills.text_normalizer import normalizer


class FoodParserPipeline:
    """
    Level 1 AI Pipeline: Багаторівневий конвеєр парсингу тексту.
    Повністю позбавлений хардкоду. Правила імпортуються з constants.py.
    """

    @classmethod
    def preprocess(cls, text: str) -> str | None:
        """Етап 1: Нормалізація та Spacing Fix."""
        if not text or not isinstance(text, str):
            return None

        text = text.lower().strip()
        text = text.replace(",", ".")

        # Розділяємо літери та цифри в ОДВА боки (Курка500г -> Курка 500 г)
        text = re.sub(r"(\d)([^\W\d_])", r"\1 \2", text)
        text = re.sub(r"([^\W\d_])(\d)", r"\1 \2", text)

        # Зачищаємо множинні пробіли
        text = re.sub(r"\s+", " ", text).strip()
        return text

    @classmethod
    def regex_parse(
        cls, text: str, locale: str = settings.DEFAULT_LOCALE
    ) -> dict | None:
        """Етап 2: Основний Food Extractor."""

        # Відсіюємо складні запити (залишаємо для LLM)
        if len(re.findall(r"\b\d+(?:\.\d+)?\b", text)) > 1 or any(
            w in text for w in COMPLEX_WORDS
        ):
            return None

        # Жорсткий Fallback-фільтр для брендів та абстракцій
        if any(fw in text for fw in FALLBACK_KEYWORDS):
            return None

        # Динамічно завантажуємо патерни з констант
        unit_pattern = PARSER_UNITS.get(locale, PARSER_UNITS["en"])
        portion_pattern = PARSER_PORTIONS.get(locale, PARSER_PORTIONS["en"])

        # Одиниця виміру (якщо є) повинна мати границю слова або кінець рядка
        unit_regex = rf"(?P<unit>{unit_pattern}|{portion_pattern})(?=\s|$)"

        # Патерн 1: Кількість [Одиниця] Назва (напр. "500 г курка")
        p1 = rf"^(?P<quantity>\d+(?:\.\d+)?)\s*(?:{unit_regex})?\s+(?P<food>.+)$"
        # Патерн 2: Назва Кількість [Одиниця] (напр. "Курка 500 г")
        p2 = rf"^(?P<food>.+?)\s+(?P<quantity>\d+(?:\.\d+)?)\s*(?:{unit_regex})?$"

        # Шукаємо збіг за будь-яким патерном
        match = re.search(p1, text, re.IGNORECASE)
        if not match:
            match = re.search(p2, text, re.IGNORECASE)

        if match:
            try:
                amount = float(match.group("quantity"))

                # Захист від нульової або від'ємної ваги
                if amount <= 0:
                    return None

                # Захист від популярних чисел-брендів у назвах (без явних одиниць виміру)
                raw_unit = match.groupdict().get("unit")
                if not raw_unit and amount in [24, 365]:
                    return None
                raw_unit = match.groupdict().get("unit")
                raw_food = match.group("food").strip()

                # Відсікаємо сміття після екстракції
                if raw_food.startswith("гг ") or raw_food.endswith(" гг"):
                    return None

                clean_food = re.sub(r"[^\w\s]", "", raw_food).strip()
                if len(clean_food) < 2:
                    return None

                # Етап 3: Unit Inference
                unit = cls.unit_inference(amount, raw_unit, locale)

                # Етап 4: Нормалізація слова
                normalized_food = normalizer.normalize(clean_food, locale=locale)
                if raw_unit and raw_unit.lower() in CONVERSION_TO_STANDARD_UNITS:
                    amount *= 1000.0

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
        """Визначає кінцеву одиницю виміру для БД, спираючись на мапінг з констант."""
        if not raw_unit:
            return "шт" if amount <= 15 else "г"

        raw_unit = raw_unit.lower()

        if raw_unit in UNIT_MAPPINGS["weight_kilo"]:
            return "г"
        if raw_unit in UNIT_MAPPINGS["volume"]:
            return "мл"

        portions = PARSER_PORTIONS.get(locale, "").split("|")
        if raw_unit in portions or raw_unit in UNIT_MAPPINGS["pieces"]:
            return "шт"

        return "г"

    @classmethod
    def parse_simple_query(
        cls, text: str, locale: str = settings.DEFAULT_LOCALE
    ) -> dict | None:
        from app.core.constants import (
            FRACTION_EDGE_CASE_PATTERN,  # <-- Додано
            GARBAGE_PREFIXES_PATTERN,
            SMART_DEFAULT_PIECES_LIMIT,
            TYPO_DOUBLE_LETTERS_PATTERN,  # <-- Додано
        )

        # 0. Cheap Edge Filter
        if not any(char.isalpha() for char in text):
            raise DomainError("not_food")

        processed_text = cls.preprocess(text)
        if not processed_text:
            return None

        # 1. Відрізаємо розмовне сміття згідно з константами
        clean_text = re.sub(GARBAGE_PREFIXES_PATTERN, "", processed_text).strip()

        # 2. Складні бренди та абстракції
        if any(fw in clean_text for fw in FALLBACK_KEYWORDS):
            return None
        # ЗАХИСТ 1: Відловлюємо неповні дроби через константу
        if re.search(FRACTION_EDGE_CASE_PATTERN, clean_text):
            return None

        # ЗАХИСТ 2: Відловлюємо друкарські помилки через константу
        if re.search(TYPO_DOUBLE_LETTERS_PATTERN, clean_text.lower()):
            return None

        # 3. Універсальний пошук [Число + Одиниця] у БУДЬ-ЯКОМУ місці рядка
        unit_pattern = PARSER_UNITS.get(locale, PARSER_UNITS["en"])
        pattern = rf"(?P<amount>\d+(?:[.,]\d+)?)\s*(?P<unit>{unit_pattern})?\b"

        match = re.search(pattern, clean_text, re.IGNORECASE)

        # Якщо немає цифр, або запит складний ("і", "та") - йдемо в LLM
        if not match or cls.is_complex_query(clean_text):
            has_digits = bool(re.search(r"\d", clean_text))
            if has_digits or not match:
                return None

        amount = float(match.group("amount").replace(",", "."))
        raw_unit = match.group("unit")
        # ЗАХИСТ: Нульова або від'ємна вага йде в LLM
        if amount <= 0:
            return None
        # 4. Визначаємо одиницю виміру (Inference)
        unit = "г"
        if raw_unit:
            raw_unit = raw_unit.lower()
            for std_unit, aliases in UNIT_MAPPINGS.items():
                if raw_unit in aliases:
                    if std_unit == "pieces":
                        unit = "шт"
                    elif std_unit == "weight_kilo":
                        amount *= 1000
                        unit = "г"
                    elif std_unit == "volume":
                        if raw_unit in ["л", "l"]:
                            amount *= 1000
                        unit = "мл"
                    break
        else:
            # Смарт-дефолт на основі константи
            if amount <= SMART_DEFAULT_PIECES_LIMIT:
                unit = "шт"

        # 5. Екстракція назви їжі
        food_name = re.sub(
            pattern, "", clean_text, count=1, flags=re.IGNORECASE
        ).strip()
        food_name = re.sub(r"^[,\s]+|[,\s]+$", "", food_name)

        if not food_name or len(food_name) < 2:
            # Навіть якщо знайшли цифри, але зникла їжа (напр. юзер написав просто "100г")
            raise DomainError("not_food")

        from app.core.skills.text_normalizer import normalizer

        return {
            "amount": amount,
            "unit": unit,
            "food_name": normalizer.normalize(food_name, locale=locale),
        }

    @classmethod
    def is_complex_query(cls, text: str) -> bool:
        """Ізольована логіка визначення потреби в LLM."""
        return len(re.findall(r"\d+(?:[.,]\d+)?", text)) > 1 or any(
            w in text for w in COMPLEX_WORDS
        )
