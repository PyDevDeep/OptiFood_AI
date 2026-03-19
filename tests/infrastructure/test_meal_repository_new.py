from unittest.mock import AsyncMock, MagicMock

import pytest

from app.infrastructure.database.models import Meal, MealItem
from app.infrastructure.database.repositories.meal_repository import MealRepository
from app.schemas.food import (
    MealCreateDTO,
    MealItemDTO,
    MealItemResponseDTO,
    MealResponseDTO,
)


@pytest.mark.asyncio
async def test_create_meal_with_items_success():
    """Перевіряє, що репозиторій коректно створює Meal та MealItem і зберігає їх у БД."""
    session_mock = AsyncMock()
    session_mock.add = MagicMock()  # session.add є синхронним
    session_mock.flush = AsyncMock()

    repo = MealRepository(session_mock)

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

    # ВИПРАВЛЕНО: Використовуємо строгий DTO замість словників
    meal_dto = MealCreateDTO(
        user_id=1,
        total_calories=400.0,
        total_protein=40.0,
        total_fat=20.0,
        total_carbs=0.0,
        items=[
            MealItemDTO(
                product_id=99,
                name="Куриця",
                grams=200.0,
                calories=400.0,
                protein=40.0,
                fat=20.0,
                carbs=0.0,
                source="ai",
            )
        ],
    )

    result = await repo.create_meal_with_items(meal_dto)

    assert session_mock.add.call_count == 2
    assert session_mock.flush.call_count == 2

    added_objects = [call.args[0] for call in session_mock.add.call_args_list]

    meal_obj = added_objects[0]
    assert isinstance(meal_obj, Meal)
    assert meal_obj.user_id == 1
    assert meal_obj.total_calories == 400.0

    meal_item_obj = added_objects[1]
    assert isinstance(meal_item_obj, MealItem)
    assert meal_item_obj.product_id == 99
    assert meal_item_obj.food_name == "Куриця"

    assert result == expected_dto


@pytest.mark.asyncio
async def test_create_meal_multiple_items():
    """Перевіряє збереження прийому їжі з декількома інгредієнтами."""
    session_mock = AsyncMock()
    session_mock.add = MagicMock()
    session_mock.flush = AsyncMock()

    repo = MealRepository(session_mock)
    repo.get_full_meal = AsyncMock()

    # ВИПРАВЛЕНО: Використовуємо строгий DTO замість словників
    meal_dto = MealCreateDTO(
        user_id=1,
        total_calories=500.0,
        total_protein=10.0,
        total_fat=20.0,
        total_carbs=30.0,
        items=[
            MealItemDTO(
                product_id=1,
                name="Продукт 1",
                grams=100.0,
                calories=100.0,
                protein=1.0,
                fat=1.0,
                carbs=1.0,
                source="ai",
            ),
            MealItemDTO(
                product_id=2,
                name="Продукт 2",
                grams=200.0,
                calories=400.0,
                protein=9.0,
                fat=19.0,
                carbs=29.0,
                source="ai",
            ),
        ],
    )

    await repo.create_meal_with_items(meal_dto)

    # 1 Meal + 2 MealItems
    assert session_mock.add.call_count == 3
