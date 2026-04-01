from unittest.mock import AsyncMock, patch

import pytest

from app.core.skills.nutrition_calc import analyze_food_text


class TestNutritionCalc:
    @pytest.mark.asyncio
    @patch(
        "app.core.skills.nutrition_calc.AIService.analyze_text", new_callable=AsyncMock
    )
    async def test_analyze_food_text_valid_json(self, mock_analyze_text):
        """Перевіряє ідеальний сценарій: LLM повертає коректний масив продуктів."""
        # ВИПРАВЛЕНО: AIService повертає словник, а не рядок
        mock_response = {
            "items": [
                {
                    "name": "Гречка",
                    "amount": 200,
                    "unit": "г",
                    "calories_per_100g": 343,
                    "protein_per_100g": 13.0,
                    "fat_per_100g": 3.4,
                    "carbs_per_100g": 71.5,
                }
            ]
        }
        mock_analyze_text.return_value = mock_response

        result = await analyze_food_text("200г вареної гречки", "uk")

        assert result is not None
        assert len(result) == 1
        assert result[0].name == "Гречка"
        assert result[0].amount == 200.0
        assert result[0].calories_per_100g == 368.6
        assert result[0].source == "openai_text"
        mock_analyze_text.assert_called_once()

    @pytest.mark.asyncio
    @patch(
        "app.core.skills.nutrition_calc.AIService.analyze_text", new_callable=AsyncMock
    )
    async def test_analyze_food_text_hallucination_macros_exceed_100g(
        self, mock_analyze_text
    ):
        """
        Перевіряє захист від математичної маячні:
        Оскільки сума макронутрієнтів > 100г, парсер повинен відхилити цей продукт
        (Fail Fast) і повернути порожній результат.
        """
        mock_response = {
            "items": [
                {
                    "name": "Протеїновий батончик",
                    "amount": 50,
                    "unit": "г",
                    "calories_per_100g": 400,
                    "protein_per_100g": 80.0,
                    "fat_per_100g": 30.0,
                    "carbs_per_100g": 20.0,
                }
            ]
        }
        mock_analyze_text.return_value = mock_response

        result = await analyze_food_text("батончик 50г", "uk")

        # Перевіряємо, що галюцинація була успішно заблокована і відкинута
        assert not result  # Перевіряє, що result дорівнює None або []

    @pytest.mark.asyncio
    @patch(
        "app.core.skills.nutrition_calc.AIService.analyze_text", new_callable=AsyncMock
    )
    async def test_analyze_food_text_invalid_json(self, mock_analyze_text):
        """Перевіряє обробку сміттєвої відповіді."""
        # Якщо AIService не зміг розпарсити JSON, він повертає None або порожній словник
        mock_analyze_text.return_value = None

        result = await analyze_food_text("якась незрозуміла фігня", "uk")

        assert result == [] or result is None

    @pytest.mark.asyncio
    @patch(
        "app.core.skills.nutrition_calc.AIService.analyze_text", new_callable=AsyncMock
    )
    async def test_analyze_food_text_atwater_recalculation(self, mock_analyze_text):
        """Перевіряє перерахунок калорій за формулою Етвотера."""
        mock_response = {
            "items": [
                {
                    "name": "Яйце",
                    "amount": 1,
                    "unit": "шт",
                    "calories_per_100g": 500,
                    "protein_per_100g": 13.0,
                    "fat_per_100g": 11.0,
                    "carbs_per_100g": 1.1,
                    "grams_per_unit": 55.0,
                }
            ]
        }
        mock_analyze_text.return_value = mock_response

        result = await analyze_food_text("1 яйце", "uk")

        assert result is not None
        assert len(result) == 1
        assert result[0].calories_per_100g < 200, (
            "Формула Етвотера не застосована для виправлення галюцинації!"
        )

    @pytest.mark.asyncio
    @patch(
        "app.core.skills.nutrition_calc.AIService.analyze_text", new_callable=AsyncMock
    )
    async def test_analyze_food_text_discards_invalid_pydantic_item(self, mock_analyze_text):
        """Pydantic ValidationError у LLM-відповіді — item відкидається, решта повертається."""
        mock_analyze_text.return_value = {
            "items": [
                # невалідний item: від'ємна кількість
                {"name": "Сміття", "amount": -5.0, "unit": "г"},
                # валідний item
                {
                    "name": "Яблуко",
                    "amount": 150.0,
                    "unit": "г",
                    "calories_per_100g": 52.0,
                    "protein_per_100g": 0.3,
                    "fat_per_100g": 0.2,
                    "carbs_per_100g": 14.0,
                },
            ]
        }

        from app.core.skills.nutrition_calc import analyze_food_text
        result = await analyze_food_text("яблуко", "uk")

        assert result is not None
        assert len(result) == 1
        assert result[0].name == "Яблуко"
