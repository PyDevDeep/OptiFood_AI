import pytest

from app.core.skills.pre_parser import FoodParserPipeline


class TestFoodParserPipeline:
    @pytest.mark.parametrize(
        "text, locale, expected_amount, expected_unit, expected_name_part",
        [
            # Базові випадки
            ("250г курка", "uk", 250.0, "г", "курк"),
            ("1.5 кг яблук", "uk", 1.5, "г", "яблук"),
            ("2 яйця", "uk", 2.0, "шт", "яйц"),
            ("150 мл молока", "uk", 150.0, "мл", "молок"),
            # ПІДСТУПНІ ВИПАДКИ (Edge Cases)
            (
                "1,5 кг м'яса",
                "uk",
                1.5,
                "г",
                "мяс",
            ),  # Кома замість крапки. Пунктуація вирізається ("м'яса" -> "мяса")
            (
                "  200   ml    coca-cola ",
                "en",
                200.0,
                "мл",
                "cocacola",
            ),  # Екстремальні пробіли, дефіс
            (
                "0.5l water",
                "en",
                0.5,
                "мл",
                "water",
            ),  # Злите написання букви 'l' і слова
            ("150 ГР СИРУ", "uk", 150.0, "г", "сир"),  # Перевірка на case-insensitivity
            ("5шт банани", "uk", 5.0, "шт", "банан"),  # Відсутність пробілу після цифри
            # Нові граничні випадки для курки та одиниць
            ("500гр Курка", "uk", 500.0, "г", "курк"),  # Назва після одиниці
            ("500грам Курка", "uk", 500.0, "г", "курк"),
            ("500г Курка", "uk", 500.0, "г", "курк"),
            ("0.5кг Курка", "uk", 0.5, "г", "курк"),
            ("0,5кг Курка", "uk", 0.5, "г", "курк"),
            ("500 Курка", "uk", 500.0, "г", "курк"),  # Без одиниці
            # Для штук
            ("2 шт яйця", "uk", 2.0, "шт", "яйц"),
        ],
    )
    def test_successful_parsing(
        self, text, locale, expected_amount, expected_unit, expected_name_part
    ):
        """Перевіряє коректне розпізнавання кількості, одиниць та назви в складних умовах."""
        result = FoodParserPipeline.parse_simple_query(text, locale)

        assert result is not None, f"FAIL: Запит '{text}' мав розпізнатися локально."
        assert result["amount"] == expected_amount, (
            f"FAIL: Вага. Очікувано {expected_amount}, отримано {result['amount']}"
        )
        assert result["unit"] == expected_unit, (
            f"FAIL: Одиниця. Очікувано '{expected_unit}', отримано '{result['unit']}'"
        )
        assert expected_name_part in result["food_name"], (
            f"FAIL: Назва. '{expected_name_part}' відсутнє у '{result['food_name']}'"
        )

    @pytest.mark.parametrize(
        "text, locale",
        [
            # Складні запити
            ("150г курки і 200г рису", "uk"),  # Два числа
            ("10g sugar + 20g salt", "en"),  # Плюс та два числа
            ("150г сиру з медом", "uk"),  # Прийменник 'з'
            # ПІДСТУПНІ FALLBACK-КЕЙСИ (Мають обов'язково йти в LLM)
            (
                "кава без цукру",
                "uk",
            ),  # Немає цифр на початку (Regex впаде, і це правильно)
            (
                ".5 cup rice",
                "en",
            ),  # Починається з крапки (Regex очікує хоча б одну цифру)
            ("пів кіла яблук", "uk"),  # Текстовий опис кількості
            ("100г", "uk"),  # Вказана вага, але немає назви продукту
            ("100", "uk"),  # Тільки число
            ("   ", "uk"),  # Порожній рядок
            # Нові граничні fallback
            ("500гг Курка", "uk"),  # Подвійна одиниця
            ("Курка 500гг", "uk"),
            ("Курка -500г", "uk"),  # Від'ємне
            ("Курка 0", "uk"),  # Нуль
            # Тести на основі даних з parser_test.txt для випадків без кількості або з пунктуацією без кількості
            ("+Food", "uk"),
            ("-Food", "uk"),
        ],
    )
    def test_fallback_to_llm(self, text, locale):
        """Перевіряє, що парсер відсікає сміття і віддає складні задачі Оркестратору."""
        result = FoodParserPipeline.parse_simple_query(text, locale)
        assert result is None, (
            f"FAIL: Запит '{text}' мав повернути None (для LLM), але парсер повернув: {result}"
        )
