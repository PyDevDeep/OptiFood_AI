from unittest.mock import AsyncMock, MagicMock

import pytest

from app.core.services.nutrition_calculator import NutritionCalculator
from app.core.services.nutrition_service import MealService
from app.schemas.food import FoodItemDTO, ItemUpdateContextDTO, MealResponseDTO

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

    # 1. Мокаємо користувача
    mock_user = MagicMock(id=1, telegram_id=123456789)
    mock_uow.users.get_by_telegram_id.return_value = mock_user

    # 2. Мокаємо створення/отримання продуктів
    mock_product = MagicMock(id=99)
    mock_uow.products.get_or_create_bulk.return_value = {"nm_Тест": mock_product}

    # 3. Мокаємо створення прийому їжі
    mock_meal_orm = MagicMock(
        id=1,
        total_calories=300.0,
        total_protein=0.0,
        total_fat=0.0,
        total_carbs=0.0,
        items=[],
    )
    mock_uow.meals.create_meal_with_items.return_value = mock_meal_orm

    # ВИДАЛЕНО: mock_uow.meals.get_full_meal.return_value = ... (не потрібне)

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

    # 4. Викликаємо сервіс
    meal_service = MealService(uow=mock_uow)
    result = await meal_service.process_and_save_meal(telegram_id=123456789, raw_items=[item])

    # 5. Перевіряємо атрибути повернутого DTO
    assert isinstance(result, MealResponseDTO)
    assert result.total_calories == 300.0
    assert result.meal_id == 1

    # 6. Перевіряємо виклики UoW
    mock_uow.users.get_by_telegram_id.assert_called_once_with(123456789)
    mock_uow.products.get_or_create_bulk.assert_called_once()
    mock_uow.meals.create_meal_with_items.assert_called_once()

    # ВИДАЛЕНО: mock_uow.meals.get_full_meal.assert_called_once_with(1)


# ==========================================
# ТЕСТИ ДЛЯ NutritionCalculator (непокриті методи)
# ==========================================


def make_item(
    name: str = "Курка",
    source: str = "ai",
    calories_per_100g: float = 165.0,
    protein_per_100g: float = 31.0,
    fat_per_100g: float = 3.6,
    carbs_per_100g: float = 0.0,
    amount: float = 100.0,
    unit: str = "г",
    grams_per_unit: float = 1.0,
    **kwargs,
) -> FoodItemDTO:
    return FoodItemDTO(
        name=name,
        source=source,  # type: ignore[arg-type]
        calories_per_100g=calories_per_100g,
        protein_per_100g=protein_per_100g,
        fat_per_100g=fat_per_100g,
        carbs_per_100g=carbs_per_100g,
        amount=amount,
        unit=unit,
        grams_per_unit=grams_per_unit,
        **kwargs,
    )


def make_context(
    meal_id: int = 1,
    user_id: int = 1,
    food_name: str = "Курка",
    old_cal: float = 165.0,
    old_prot: float = 31.0,
    old_fat: float = 3.6,
    old_carb: float = 0.0,
    old_fiber: float = 0.0,
    old_alcohol: float = 0.0,
    product_cal: float = 165.0,
    product_prot: float = 31.0,
    product_fat: float = 3.6,
    product_carb: float = 0.0,
    product_fiber: float = 0.0,
    product_alcohol: float = 0.0,
) -> ItemUpdateContextDTO:
    return ItemUpdateContextDTO(
        meal_id=meal_id,
        user_id=user_id,
        food_name=food_name,
        old_cal=old_cal,
        old_prot=old_prot,
        old_fat=old_fat,
        old_carb=old_carb,
        old_fiber=old_fiber,
        old_alcohol=old_alcohol,
        product_cal=product_cal,
        product_prot=product_prot,
        product_fat=product_fat,
        product_carb=product_carb,
        product_fiber=product_fiber,
        product_alcohol=product_alcohol,
    )


class TestCalculateDeltas:
    def test_basic_delta(self):
        ctx = make_context(old_cal=165.0, old_prot=31.0, old_fat=3.6, old_carb=0.0)
        new_macros, deltas = NutritionCalculator.calculate_deltas(ctx, new_weight=200.0)
        assert new_macros["weight"] == 200.0
        assert new_macros["cal"] == round(165.0 * 2.0, 1)
        assert round(deltas.cal, 1) == round(165.0 * 2.0 - 165.0, 1)

    def test_delta_with_fiber_and_alcohol(self):
        ctx = make_context(
            old_fiber=2.0,
            old_alcohol=0.0,
            product_fiber=5.0,
            product_alcohol=1.0,
        )
        new_macros, deltas = NutritionCalculator.calculate_deltas(ctx, new_weight=100.0)
        assert new_macros["fiber"] == 5.0
        assert new_macros["alcohol"] == 1.0
        assert round(deltas.fiber, 1) == 3.0


class TestRecalculateCalories:
    def test_with_fiber_and_alcohol(self):
        result = NutritionCalculator.recalculate_calories(
            protein=10.0, fat=5.0, carbs=20.0, fiber=5.0, alcohol=2.0
        )
        # net_carbs = 20 - 5 = 15; cal = 10*4 + 5*9 + 15*4 + 5*2 + 2*7 = 40+45+60+10+14 = 169
        assert result == 169.0

    def test_fiber_exceeds_carbs_clamps_to_zero(self):
        result = NutritionCalculator.recalculate_calories(
            protein=10.0, fat=5.0, carbs=5.0, fiber=10.0
        )
        # net_carbs = max(0, 5-10) = 0
        assert result == (10 * 4 + 5 * 9 + 0 * 4 + 10 * 2)


class TestCalculateCustomWeight:
    def test_custom_weight(self):
        product = make_item(calories_per_100g=200.0, protein_per_100g=20.0, fat_per_100g=10.0)
        result = NutritionCalculator.calculate_custom_weight(product, 150.0)
        assert result["weight"] == 150.0
        assert result["cal"] == 300.0
        assert result["prot"] == 30.0


class TestValidateAtwater:
    def test_valid_dto(self):
        item = make_item(
            calories_per_100g=165.0, protein_per_100g=31.0, fat_per_100g=3.6, carbs_per_100g=0.0
        )
        assert NutritionCalculator.validate_atwater(item) is True

    def test_valid_dict(self):
        d = {
            "calories_per_100g": 165.0,
            "protein_per_100g": 31.0,
            "fat_per_100g": 3.6,
            "carbs_per_100g": 0.0,
        }
        assert NutritionCalculator.validate_atwater(d) is True

    def test_negative_value_fails(self):
        d = {
            "calories_per_100g": 165.0,
            "protein_per_100g": -1.0,
            "fat_per_100g": 3.6,
            "carbs_per_100g": 0.0,
        }
        assert NutritionCalculator.validate_atwater(d) is False

    def test_large_discrepancy_fails(self):
        # Заявлено 500 ккал, але макроси дають ~165 — різниця > 30%
        item = make_item(
            calories_per_100g=500.0, protein_per_100g=31.0, fat_per_100g=3.6, carbs_per_100g=0.0
        )
        assert NutritionCalculator.validate_atwater(item) is False

    def test_zero_calculated_with_high_declared_fails(self):
        # Всі макроси 0, але заявлено 100 ккал
        item = make_item(
            calories_per_100g=100.0, protein_per_100g=0.0, fat_per_100g=0.0, carbs_per_100g=0.0
        )
        assert NutritionCalculator.validate_atwater(item) is False


class TestSanitizeDto:
    def test_valid_dto_passes(self):
        item = make_item(
            calories_per_100g=500.0, protein_per_100g=31.0, fat_per_100g=3.6, carbs_per_100g=0.0
        )
        result = NutritionCalculator.sanitize_dto(item)
        assert result is not None

    def test_short_name_rejected(self):
        item = make_item(name="А")
        result = NutritionCalculator.sanitize_dto(item, min_name_length=2)
        assert result is None

    def test_gibberish_name_rejected(self):
        item = make_item(name="xzxzxzx")
        result = NutritionCalculator.sanitize_dto(item, vowels="аеіоуюяєї")
        assert result is None

    def test_macros_exceed_limit_rejected(self):
        item = make_item(protein_per_100g=60.0, fat_per_100g=50.0, carbs_per_100g=40.0)
        result = NutritionCalculator.sanitize_dto(item)
        assert result is None

    def test_calories_recalculated(self):
        # Заявлено завищені калорії — sanitize_dto має перерахувати за Atwater
        item = make_item(
            calories_per_100g=200.0,
            protein_per_100g=10.0,
            fat_per_100g=5.0,
            carbs_per_100g=10.0,
        )
        result = NutritionCalculator.sanitize_dto(item)
        assert result is not None
        expected = NutritionCalculator.recalculate_calories(10.0, 5.0, 10.0)
        assert result.calories_per_100g == expected
