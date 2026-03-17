from unittest.mock import AsyncMock, MagicMock

import pytest

from app.infrastructure.database.models import Meal, MealItem
from app.infrastructure.database.repositories.meal_repository import MealRepository
from app.schemas.food import MealItemResponseDTO, MealResponseDTO


@pytest.mark.asyncio
async def test_create_meal_with_items_success():
    """Перевіряє, що репозиторій коректно створює Meal та MealItem і зберігає їх у БД."""
    session_mock = AsyncMock()
    session_mock.add = MagicMock()  # session.add є синхронним
    session_mock.flush = AsyncMock()

    repo = MealRepository(session_mock)

    # Імітуємо відповідь методу get_full_meal_dict, щоб не мокати складні SQL-селекти
    expected_dto = MealResponseDTO(
        meal_id=1,
        total_calories=400.0,
        total_protein=40.0,
        total_fat=20.0,
        total_carbs=0.0,
        items=[
            MealItemResponseDTO(
                id=1,
                name="Куриця",
                weight=200.0,
                cal=400.0,
                prot=40.0,
                fat=20.0,
                carb=0.0,
            )
        ],
    )
    repo.get_full_meal = AsyncMock(return_value=expected_dto)

    meal_totals = {"cal": 400.0, "prot": 40.0, "fat": 20.0, "carb": 0.0}
    items_data = [
        {
            "product_id": 99,
            "name": "Куриця",
            "weight": 200.0,
            "cal": 400.0,
            "prot": 40.0,
            "fat": 20.0,
            "carb": 0.0,
        }
    ]

    result = await repo.create_meal_with_items(
        user_id=1, meal_totals=meal_totals, items_data=items_data
    )

    # 1. Перевірка кількості викликів до БД
    assert session_mock.add.call_count == 2  # 1 Meal + 1 MealItem
    assert session_mock.flush.call_count == 2

    # 2. Перевірка правильності створених ORM об'єктів
    added_objects = [call.args[0] for call in session_mock.add.call_args_list]

    meal_obj = added_objects[0]
    assert isinstance(meal_obj, Meal)
    assert meal_obj.user_id == 1
    assert meal_obj.total_calories == 400.0

    meal_item_obj = added_objects[1]
    assert isinstance(meal_item_obj, MealItem)
    assert meal_item_obj.product_id == 99
    assert meal_item_obj.food_name == "Куриця"

    # 3. Перевірка контракту повернення
    assert result == expected_dto


@pytest.mark.asyncio
async def test_create_meal_multiple_items():
    """Перевіряє збереження прийому їжі з декількома інгредієнтами."""
    session_mock = AsyncMock()
    session_mock.add = MagicMock()
    session_mock.flush = AsyncMock()

    repo = MealRepository(session_mock)
    repo.get_full_meal = AsyncMock()

    meal_totals = {"cal": 500.0, "prot": 10.0, "fat": 20.0, "carb": 30.0}
    items_data = [
        {
            "product_id": 1,
            "name": "Продукт 1",
            "weight": 100,
            "cal": 100,
            "prot": 1,
            "fat": 1,
            "carb": 1,
        },
        {
            "product_id": 2,
            "name": "Продукт 2",
            "weight": 200,
            "cal": 400,
            "prot": 9,
            "fat": 19,
            "carb": 29,
        },
    ]

    await repo.create_meal_with_items(
        user_id=1, meal_totals=meal_totals, items_data=items_data
    )

    # 1 Meal + 2 MealItems
    assert session_mock.add.call_count == 3
