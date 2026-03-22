import pytest

from app.core.skills.pre_parser import FoodParserPipeline
from app.infrastructure.parsing.file_provider import FileParsingRuleProvider

# Ініціалізуємо провайдер для тестів
rule_provider = FileParsingRuleProvider()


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
