from unittest.mock import AsyncMock, patch

import pytest

from app.core.services.nutrition_service import NutritionService
from app.schemas.food import FoodItemDTO


@pytest.mark.asyncio
async def test_calculate_macros_by_weight():
    """Тестує розрахунок макросів на основі ваги (грами)."""
    item = FoodItemDTO(
        name="Куриця",
        brand="Generic",
        calories_per_100g=200.0,
        protein_per_100g=20.0,
        fat_per_100g=10.0,
        carbs_per_100g=0.0,
        amount=250.0,
        unit="g",
        grams_per_unit=1.0,  # Pydantic вимагає > 0
        source="ai"
    )
    res = NutritionService.calculate_macros(item)
    assert res["cal"] == 500.0
    assert res["weight"] == 250.0


@pytest.mark.asyncio
async def test_calculate_macros_by_units():
    """Тестує розрахунок на основі кількості штук."""
    item = FoodItemDTO(
        name="Яйце",
        brand="Generic",
        calories_per_100g=150.0,
        protein_per_100g=12.0,
        fat_per_100g=10.0,
        carbs_per_100g=1.0,
        grams_per_unit=50.0,
        amount=3.0,
        unit="units",
        source="ai"
    )
    res = NutritionService.calculate_macros(item)
    assert res["weight"] == 150.0
    assert res["cal"] == 225.0


@pytest.mark.asyncio
async def test_calculate_macros_zero_calories():
    """Перевіряє розрахунок для продуктів з нульовою калорійністю (вода)."""
    item = FoodItemDTO(
        name="Вода",
        brand="Моршинська",
        calories_per_100g=0.0,
        protein_per_100g=0.0,
        fat_per_100g=0.0,
        carbs_per_100g=0.0,
        amount=500.0,
        unit="g",
        grams_per_unit=1.0,
        source="ai"
    )
    res = NutritionService.calculate_macros(item)
    assert res["cal"] == 0.0
    assert res["weight"] == 500.0  # Виправлено з amount на weight


@pytest.mark.asyncio
async def test_calculate_macros_rounding():
    """Перевіряє правильність округлення до 1 знака після коми."""
    item = FoodItemDTO(
        name="Горіхи",
        brand="Generic",
        calories_per_100g=654.32,
        protein_per_100g=15.25,
        fat_per_100g=60.88,
        carbs_per_100g=7.12,
        amount=33.0,
        unit="g",
        grams_per_unit=1.0,
        source="ai"
    )
    res = NutritionService.calculate_macros(item)
    assert res["cal"] == 215.9


@pytest.mark.asyncio
async def test_process_and_save_items_integration():
    """Тестує інтеграцію сервісу з репозиторієм через UnitOfWork."""
    mock_uow = AsyncMock()
    mock_uow.__aenter__.return_value = mock_uow
    mock_uow.meals.save_calculated_items.return_value = {
        "total_calories": 300.0,
        "items": [],
    }

    item = FoodItemDTO(
        name="Тест",
        brand="Бренд",
        calories_per_100g=100.0,
        amount=300.0,
        unit="g",
        grams_per_unit=1.0,
        source="ai"
    )

    with patch("app.infrastructure.database.uow.UnitOfWork", return_value=mock_uow):
        result = await NutritionService.process_and_save_meal(
            telegram_id=123, raw_items=[item]
        )

    assert result["total_calories"] == 300.0
    # Просто перевіряємо, що метод репозиторію був викликаний
    mock_uow.meals.save_calculated_items.assert_called_once()
