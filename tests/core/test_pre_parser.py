import pytest

from app.core.skills.pre_parser import FoodParserPipeline
from app.infrastructure.parsing.file_provider import FileParsingRuleProvider

# Ініціалізуємо провайдер для тестів
rule_provider = FileParsingRuleProvider()


class TestPreprocess:
    def test_returns_none_for_empty_string(self):
        assert FoodParserPipeline.preprocess("") is None

    def test_returns_empty_string_for_whitespace(self):
        assert FoodParserPipeline.preprocess("   ") == ""

    def test_lowercases_and_strips(self):
        assert FoodParserPipeline.preprocess("  КУРКА  ") == "курка"

    def test_replaces_comma_with_dot(self):
        assert FoodParserPipeline.preprocess("1,5кг") == "1.5 кг"

    def test_inserts_space_between_digit_and_letter(self):
        result = FoodParserPipeline.preprocess("200г")
        assert result == "200 г"

    def test_inserts_space_between_letter_and_digit(self):
        result = FoodParserPipeline.preprocess("г200")
        assert result == "г 200"

    def test_collapses_multiple_spaces(self):
        result = FoodParserPipeline.preprocess("курка   200   г")
        assert result == "курка 200 г"


class TestUnitInference:
    def setup_method(self):
        self.rules = rule_provider.get_rules("uk")

    def test_no_unit_small_amount_returns_sht(self):
        result = FoodParserPipeline.unit_inference(5.0, None, "uk", self.rules)
        assert result == "шт"

    def test_no_unit_large_amount_returns_grams(self):
        result = FoodParserPipeline.unit_inference(100.0, None, "uk", self.rules)
        assert result == "г"

    def test_kilo_unit_returns_grams(self):
        result = FoodParserPipeline.unit_inference(1.0, "кг", "uk", self.rules)
        assert result == "г"

    def test_volume_unit_returns_ml(self):
        result = FoodParserPipeline.unit_inference(200.0, "мл", "uk", self.rules)
        assert result == "мл"

    def test_litr_unit_returns_ml(self):
        result = FoodParserPipeline.unit_inference(1.0, "л", "uk", self.rules)
        assert result == "мл"

    def test_piece_unit_returns_sht(self):
        result = FoodParserPipeline.unit_inference(3.0, "шт", "uk", self.rules)
        assert result == "шт"

    def test_unknown_unit_returns_grams(self):
        result = FoodParserPipeline.unit_inference(100.0, "порція", "uk", self.rules)
        assert result == "г"

    def test_portion_unit_returns_sht(self):
        result = FoodParserPipeline.unit_inference(1.0, "скибка", "uk", self.rules)
        assert result == "шт"


class TestRegexParse:
    def setup_method(self):
        self.rules = rule_provider.get_rules("uk")

    def test_quantity_before_food(self):
        result = FoodParserPipeline.regex_parse("200г курка", "uk", self.rules)
        assert result is not None
        assert result["amount"] == 200.0
        assert result["unit"] == "г"

    def test_food_before_quantity(self):
        result = FoodParserPipeline.regex_parse("курка 200г", "uk", self.rules)
        assert result is not None
        assert result["amount"] == 200.0

    def test_returns_none_for_multiple_numbers(self):
        result = FoodParserPipeline.regex_parse("курка 200 і рис 100", "uk", self.rules)
        assert result is None

    def test_returns_none_for_complex_word(self):
        rules = rule_provider.get_rules("uk")
        # "з" is a complex_word separator
        result = FoodParserPipeline.regex_parse("м'ясо з картоплею", "uk", rules)
        assert result is None

    def test_returns_none_for_fallback_keyword(self):
        rules = rule_provider.get_rules("uk")
        fallback_kw = rules["fallback_keywords"][0]
        result = FoodParserPipeline.regex_parse(f"курка {fallback_kw}", "uk", rules)
        assert result is None

    def test_returns_none_for_short_food_name(self):
        result = FoodParserPipeline.regex_parse("200г а", "uk", self.rules)
        assert result is None

    def test_kilo_conversion_multiplies_by_1000(self):
        result = FoodParserPipeline.regex_parse("1кг курка", "uk", self.rules)
        assert result is not None
        assert result["amount"] == 1000.0
        assert result["unit"] == "г"

    def test_returns_none_for_zero_amount(self):
        result = FoodParserPipeline.regex_parse("0г курка", "uk", self.rules)
        assert result is None

    def test_returns_none_for_double_г_prefix(self):
        result = FoodParserPipeline.regex_parse("200г гг курка", "uk", self.rules)
        assert result is None


class TestFoodParserPipeline:
    @pytest.mark.parametrize(
        "query, expected_name, expected_amount, expected_unit",
        [
            ("курка 200", "курко", 200.0, "г"),
            ("яйце 2 шт", "яйце", 2.0, "шт"),
            ("молоко 0.5 л", "молоко", 500.0, "мл"),
            ("гречка 1.5 кг", "гречка", 1500.0, "г"),
            ("вода 1.5", "вода", 1.5, "шт"),
            ("250г сир", "сир", 250.0, "г"),
        ],
    )
    def test_regex_parse_valid_cases(
        self, query, expected_name, expected_amount, expected_unit
    ):
        rules = rule_provider.get_rules("uk")
        result = FoodParserPipeline.parse_simple_query(query, "uk", rules=rules)
        assert result is not None, f"Query '{query}' failed to parse."
        assert result["food_name"] == expected_name
        assert result["amount"] == expected_amount
        assert result["unit"] == expected_unit

    def test_is_complex_query(self):
        rules = rule_provider.get_rules("uk")
        assert (
            FoodParserPipeline.is_complex_query("м'ясо з картоплею", "uk", rules=rules)
            is True
        )
        assert (
            FoodParserPipeline.is_complex_query("курка 100 г", "uk", rules=rules)
            is False
        )

    @pytest.mark.parametrize(
        "text, locale, expected_amount, expected_unit, expected_name_part",
        [
            ("250г курка", "uk", 250.0, "г", "курк"),
            ("2 яйця", "uk", 2.0, "шт", "яйц"),
            ("150 мл молока", "uk", 150.0, "мл", "молок"),
            ("1.5 кг яблук", "uk", 1500.0, "г", "яблук"),
            ("1,5 кг м'яса", "uk", 1500.0, "г", "мяс"),
            ("  200   ml    coca-cola ", "en", 200.0, "мл", "cocacola"),
            ("0.5l water", "en", 500.0, "мл", "water"),
            ("150 ГР СИРУ", "uk", 150.0, "г", "сир"),
            ("5шт банани", "uk", 5.0, "шт", "банан"),
            ("500гр Курка", "uk", 500.0, "г", "курк"),
            ("500грам Курка", "uk", 500.0, "г", "курк"),
            ("500г Курка", "uk", 500.0, "г", "курк"),
            ("0.5кг Курка", "uk", 500.0, "г", "курк"),
            ("0,5кг Курка", "uk", 500.0, "г", "курк"),
            ("500 Курка", "uk", 500.0, "г", "курк"),
            ("2 шт яйця", "uk", 2.0, "шт", "яйц"),
        ],
    )
    def test_successful_parsing(
        self, text, locale, expected_amount, expected_unit, expected_name_part
    ):
        rules = rule_provider.get_rules(locale)
        result = FoodParserPipeline.parse_simple_query(text, locale, rules=rules)

        assert result is not None, f"FAIL: Запит '{text}' мав розпізнатися локально."
        assert result["amount"] == expected_amount
        assert result["unit"] == expected_unit
        assert expected_name_part in result["food_name"]

    @pytest.mark.parametrize(
        "query",
        [
            "курка 200 і рис 100",
            "2 яйця 50 г сиру",
            "якась незрозуміла їжа без цифр",
        ],
    )
    def test_complex_and_invalid_queries_rejected(self, query):
        rules = rule_provider.get_rules("uk")
        result = FoodParserPipeline.parse_simple_query(query, "uk", rules=rules)
        assert result is None, f"Query '{query}' should have been rejected."

    @pytest.mark.parametrize(
        "text, locale",
        [
            ("150г курки і 200г рису", "uk"),
            ("10g sugar + 20g salt", "en"),
            ("150г сиру з медом", "uk"),
            ("кава без цукру", "uk"),
            (".5 cup rice", "en"),
            ("пів кіла яблук", "uk"),
            ("500гг Курка", "uk"),
            ("Курка 500гг", "uk"),
            ("Курка 0", "uk"),
            ("+Food", "uk"),
            ("-Food", "uk"),
        ],
    )
    def test_fallback_to_llm(self, text, locale):
        rules = rule_provider.get_rules(locale)
        result = FoodParserPipeline.parse_simple_query(text, locale, rules=rules)
        assert result is None

    @pytest.mark.parametrize(
        "query",
        [
            "100",
            "   ",
            "100г",
            "200 мл",
        ],
    )
    def test_hard_reject_not_food(self, query):
        from app.core.exceptions import DomainError

        rules = rule_provider.get_rules("uk")

        with pytest.raises(DomainError) as exc_info:
            FoodParserPipeline.parse_simple_query(query, "uk", rules=rules)

        assert str(exc_info.value) == "not_food"
