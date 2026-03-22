import re
from typing import Optional

from app.core.exceptions import DomainError
from app.core.skills.parsing_rules import ParsingRuleLoader
from app.core.skills.text_normalizer import normalizer


class FoodParserPipeline:
    """
    Level 1 AI Pipeline: Багаторівневий конвеєр парсингу тексту.
    Цілком ізольований від мовного хардкоду.
    """

    @classmethod
    def preprocess(cls, text: str) -> Optional[str]:
        if not text or not isinstance(text, str):
            return None

        text = text.lower().strip()
        text = text.replace(",", ".")
        text = re.sub(r"(\d)([^\W\d_])", r"\1 \2", text)
        text = re.sub(r"([^\W\d_])(\d)", r"\1 \2", text)
        text = re.sub(r"\s+", " ", text).strip()
        return text

    @classmethod
    def regex_parse(cls, text: str, locale: str) -> Optional[dict]:
        rules = ParsingRuleLoader.get_rules(locale)

        if len(re.findall(r"\b\d+(?:\.\d+)?\b", text)) > 1 or any(
            w in text for w in rules["complex_words"]
        ):
            return None

        if any(fw in text for fw in rules["fallback_keywords"]):
            return None

        unit_pattern = rules["parser_units"]
        portion_pattern = rules["parser_portions"]
        unit_regex = rf"(?P<unit>{unit_pattern}|{portion_pattern})(?=\s|$)"

        p1 = rf"^(?P<quantity>\d+(?:\.\d+)?)\s*(?:{unit_regex})?\s+(?P<food>.+)$"
        p2 = rf"^(?P<food>.+?)\s+(?P<quantity>\d+(?:\.\d+)?)\s*(?:{unit_regex})?$"

        match = re.search(p1, text, re.IGNORECASE) or re.search(p2, text, re.IGNORECASE)

        if match:
            try:
                amount = float(match.group("quantity"))
                if amount <= 0:
                    return None

                raw_unit = match.groupdict().get("unit")
                if not raw_unit and amount in [24, 365]:
                    return None

                raw_food = match.group("food").strip()

                if raw_food.startswith("гг ") or raw_food.endswith(" гг"):
                    return None

                clean_food = re.sub(r"[^\w\s]", "", raw_food).strip()
                if len(clean_food) < 2:
                    return None

                unit = cls.unit_inference(amount, raw_unit, locale, rules)
                normalized_food = normalizer.normalize(clean_food, locale=locale)

                if (
                    raw_unit
                    and raw_unit.lower() in rules["conversion_to_standard_units"]
                ):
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
    def unit_inference(
        cls, amount: float, raw_unit: Optional[str], locale: str, rules: dict
    ) -> str:
        if not raw_unit:
            return "шт" if amount <= 15 else "г"

        raw_unit = raw_unit.lower()

        if raw_unit in rules["unit_mappings"]["weight_kilo"]:
            return "г"
        if raw_unit in rules["unit_mappings"]["volume"]:
            return "мл"

        portions = rules["parser_portions"].split("|")
        if raw_unit in portions or raw_unit in rules["unit_mappings"]["pieces"]:
            return "шт"

        return "г"

    @classmethod
    def parse_simple_query(cls, text: str, locale: str) -> Optional[dict]:
        from app.core.constants import (
            FRACTION_EDGE_CASE_PATTERN,
            SMART_DEFAULT_PIECES_LIMIT,
        )

        rules = ParsingRuleLoader.get_rules(locale)

        if not any(char.isalpha() for char in text):
            raise DomainError("not_food")

        processed_text = cls.preprocess(text)
        if not processed_text:
            return None

        clean_text = re.sub(
            rules["garbage_prefixes_pattern"], "", processed_text
        ).strip()

        if any(fw in clean_text for fw in rules["fallback_keywords"]):
            return None

        if re.search(FRACTION_EDGE_CASE_PATTERN, clean_text):
            return None

        # ВИКОРИСТОВУЄМО ПАТЕРН З JSON
        if re.search(rules["typo_double_letters_pattern"], clean_text.lower()):
            return None

        unit_pattern = rules["parser_units"]
        pattern = rf"(?P<amount>\d+(?:[.,]\d+)?)\s*(?P<unit>{unit_pattern})?\b"

        match = re.search(pattern, clean_text, re.IGNORECASE)

        if not match or cls.is_complex_query(clean_text, locale):
            if bool(re.search(r"\d", clean_text)) or not match:
                return None

        amount = float(match.group("amount").replace(",", "."))
        raw_unit = match.group("unit")

        if amount <= 0:
            return None

        unit = "г"
        if raw_unit:
            raw_unit = raw_unit.lower()
            for std_unit, aliases in rules["unit_mappings"].items():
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
            if amount <= SMART_DEFAULT_PIECES_LIMIT:
                unit = "шт"

        food_name = re.sub(
            pattern, "", clean_text, count=1, flags=re.IGNORECASE
        ).strip()
        food_name = re.sub(r"^[,\s]+|[,\s]+$", "", food_name)

        if not food_name or len(food_name) < 2:
            raise DomainError("not_food")

        return {
            "amount": amount,
            "unit": unit,
            "food_name": normalizer.normalize(food_name, locale=locale),
        }

    @classmethod
    def is_complex_query(cls, text: str, locale: str) -> bool:
        rules = ParsingRuleLoader.get_rules(locale)
        return len(re.findall(r"\d+(?:[.,]\d+)?", text)) > 1 or any(
            w in text for w in rules["complex_words"]
        )
