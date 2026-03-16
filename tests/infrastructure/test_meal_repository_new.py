from unittest.mock import AsyncMock, MagicMock

import pytest

from app.infrastructure.database.models import Meal, Product, User
from app.infrastructure.database.repositories.meal_repository import MealRepository
from app.schemas.food import FoodItemDTO


@pytest.mark.asyncio
async def test_save_calculated_items_full_cycle():
    # Використовуємо AsyncMock для сесії, але синхронні методи перевизначаємо як MagicMock
    session_mock = AsyncMock()
    session_mock.add = MagicMock()  # session.add не є асинхронним в SQLAlchemy
    session_mock.flush = AsyncMock()  # session.flush — асинхронний

    # Решта логіки мока юзера
    mock_user = User(id=1, telegram_id=12345)
    mock_execute_result = MagicMock()
    mock_execute_result.scalar_one_or_none.return_value = mock_user
    mock_execute_result.scalars.return_value.all.return_value = []

    session_mock.execute.return_value = mock_execute_result

    # 2. Підготовка вхідних даних (DTO + Розраховані макроси)
    food_dto = FoodItemDTO(
        name="Куриця",
        brand="Фермерська",
        calories_per_100g=200.0,
        protein_per_100g=20.0,
        fat_per_100g=10.0,
        carbs_per_100g=0.0,
        source="ai",
    )
    items_data = [
        (
            food_dto,
            {"weight": 200.0, "cal": 400.0, "prot": 40.0, "fat": 20.0, "carb": 0.0},
        )
    ]

    repo = MealRepository(session_mock)
    result = await repo.save_calculated_items(telegram_id=12345, items_data=items_data)

    # Тепер перевірки будуть працювати без варнінгів
    session_mock.add.assert_called()
    assert result["total_calories"] == 400.0
    assert len(result["items"]) == 1
    assert result["items"][0]["name"] == "Куриця"

    # Перевіряємо, чи викликався session.add для Meal, Product та MealItem
    # Має бути мінімум 3 виклики add (meal, product, meal_item)
    assert session_mock.add.call_count >= 3

    # Перевіряємо, що flush викликався для отримання ID
    assert session_mock.flush.call_count >= 2


@pytest.mark.asyncio
async def test_save_calculated_items_user_not_found():
    """Перевіряє викидання помилки, якщо користувача не існує."""
    session_mock = AsyncMock()

    mock_execute_result = MagicMock()
    mock_execute_result.scalar_one_or_none.return_value = None
    session_mock.execute.return_value = mock_execute_result

    repo = MealRepository(session_mock)

    from app.core.exceptions import DomainError

    with pytest.raises(DomainError) as exc:
        await repo.save_calculated_items(123, [])

    assert str(exc.value) == "user_not_found"


@pytest.mark.asyncio
async def test_save_calculated_items_existing_product():
    """Перевіряє, що існуючий продукт використовується повторно, а не створюється заново."""
    session_mock = AsyncMock()
    session_mock.add = MagicMock()

    # Мокаємо юзера та існуючий продукт
    mock_user = User(id=1, telegram_id=12345)
    existing_product = Product(
        id=99, name="Банан", brand="Еквадор", calories_per_100g=90.0
    )

    mock_execute_result = MagicMock()
    mock_execute_result.scalar_one_or_none.return_value = mock_user
    # Імітуємо, що база знайшла продукт
    mock_execute_result.scalars.return_value.all.return_value = [existing_product]

    session_mock.execute.return_value = mock_execute_result

    food_dto = FoodItemDTO(
        name="Банан", brand="Еквадор", calories_per_100g=90.0, source="ai"
    )
    items_data = [
        (
            food_dto,
            {"weight": 100.0, "cal": 90.0, "prot": 1.0, "fat": 0.0, "carb": 20.0},
        )
    ]

    repo = MealRepository(session_mock)
    await repo.save_calculated_items(telegram_id=12345, items_data=items_data)

    # Перевірка: session.add(db_product) НЕ має викликатися, бо продукт вже є
    # Має додатися тільки Meal та MealItem
    added_objects = [args[0] for args, _ in session_mock.add.call_args_list]
    assert not any(
        isinstance(obj, Product) for obj in added_objects if obj is not existing_product
    )


@pytest.mark.asyncio
async def test_save_calculated_items_multiple_positions():
    """Перевіряє коректність розрахунку total_calories для декількох продуктів."""
    session_mock = AsyncMock()
    session_mock.add = MagicMock()

    mock_execute_result = MagicMock()
    mock_execute_result.scalar_one_or_none.return_value = User(id=1, telegram_id=123)
    mock_execute_result.scalars.return_value.all.return_value = []
    session_mock.execute.return_value = mock_execute_result

    items_data = [
        (
            FoodItemDTO(
                name="Кава", brand="Звичайна", calories_per_100g=2.0, source="ai"
            ),
            {"weight": 200.0, "cal": 4.0, "prot": 0.0, "fat": 0.0, "carb": 0.0},
        ),
        (
            FoodItemDTO(
                name="Торт", brand="Домашній", calories_per_100g=400.0, source="ai"
            ),
            {"weight": 100.0, "cal": 400.0, "prot": 5.0, "fat": 25.0, "carb": 40.0},
        ),
    ]
    repo = MealRepository(session_mock)
    result = await repo.save_calculated_items(telegram_id=123, items_data=items_data)

    assert result["total_calories"] == 404.0
    assert len(result["items"]) == 2


@pytest.mark.asyncio
async def test_save_calculated_items_empty_list():
    """Перевіряє поведінку при порожньому списку продуктів."""
    session_mock = AsyncMock()
    session_mock.add = MagicMock()
    mock_execute_result = MagicMock()
    mock_execute_result.scalar_one_or_none.return_value = User(id=1, telegram_id=123)
    session_mock.execute.return_value = mock_execute_result

    repo = MealRepository(session_mock)
    result = await repo.save_calculated_items(telegram_id=123, items_data=[])

    assert result["total_calories"] == 0.0
    assert result["items"] == []
