from unittest.mock import AsyncMock, MagicMock

import pytest

from app.core.services.nutrition_service import MealService
from app.core.services.nutrition_calculator import NutritionCalculator
from app.schemas.food import FoodItemDTO, MealItemResponseDTO, MealResponseDTO

# ==========================================
# ТЕСТИ ДЛЯ ЧИСТОГО ДОМЕНУ (NutritionCalculator)
# ==========================================


def test_calculate_macros_by_weight():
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
        grams_per_unit=1.0,
        source="ai",
    )
    res = NutritionCalculator.calculate_macros(item)
    assert res["cal"] == 500.0
    assert res["weight"] == 250.0


def test_calculate_macros_by_units():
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
        source="ai",
    )
    res = NutritionCalculator.calculate_macros(item)
    assert res["weight"] == 150.0
    assert res["cal"] == 225.0


def test_calculate_macros_zero_calories():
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
        source="ai",
    )
    res = NutritionCalculator.calculate_macros(item)
    assert res["cal"] == 0.0
    assert res["weight"] == 500.0


def test_calculate_macros_rounding():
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
        source="ai",
    )
    res = NutritionCalculator.calculate_macros(item)
    assert res["cal"] == 215.9


# ==========================================
# ТЕСТИ ДЛЯ APPLICATION SERVICE (MealService)
# ==========================================


@pytest.mark.asyncio
async def test_process_and_save_items_integration():
    """Тестує інтеграцію сервісу з репозиторіями через переданий UnitOfWork."""
    mock_uow = AsyncMock()

    # 1. Мокаємо створення/отримання продуктів
    mock_product = MagicMock(id=99)
    # Метод get_or_create_bulk тепер повертає словник {ключ: об'єкт}
    mock_uow.products.get_or_create_bulk.return_value = {"nm_Тест": mock_product}

    # 2. Мокаємо створення прийому їжі. Репозиторій тепер повертає ORM-об'єкт Meal
    mock_meal_orm = MagicMock(
        id=1,
        total_calories=300.0,
        total_protein=0.0,
        total_fat=0.0,
        total_carbs=0.0,
        items=[],
    )
    mock_uow.meals.create_meal_with_items.return_value = mock_meal_orm

    item = FoodItemDTO(
        name="Тест",
        brand="Бренд",
        calories_per_100g=100.0,
        protein_per_100g=0.0,
        fat_per_100g=0.0,
        carbs_per_100g=0.0,
        amount=300.0,
        unit="g",
        grams_per_unit=1.0,
        source="ai",
    )

    # 3. Викликаємо сервіс (тепер як інстанс)
    meal_service = MealService(uow=mock_uow)
    # Передаємо внутрішній user_id=1
    result = await meal_service.process_and_save_meal(user_id=1, raw_items=[item])

    # 4. Перевіряємо атрибути повернутого DTO
    assert isinstance(result, MealResponseDTO)
    assert result.total_calories == 300.0
    assert result.meal_id == 1

    # 5. Перевіряємо виклики UoW
    mock_uow.products.get_or_create_bulk.assert_called_once()
    mock_uow.meals.create_meal_with_items.assert_called_once()
