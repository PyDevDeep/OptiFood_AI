from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.infrastructure.database.models import Meal, MealItem, Product, User
from app.infrastructure.database.repositories.meal_repository import MealRepository


class TestMealRepository:
    @pytest.mark.asyncio
    async def test_save_calculated_items_user_not_found(self):
        """Перевіряє переривання транзакції, якщо користувача немає в БД."""
        session_mock = AsyncMock()
        session_mock.add = MagicMock()

        with patch.object(MealRepository, "get_user_by_tg_id", return_value=None):
            # Виправлено назву методу на актуальну
            result = await MealRepository.save_calculated_items(
                999999, [], session_mock
            )

            assert result["status"] == "error"
            assert result["message"] == "user_not_found"
            session_mock.add.assert_not_called()

    @pytest.mark.asyncio
    async def test_save_calculated_items_complex_logic(self):
        """
        Жорстка перевірка:
        1. Змішані одиниці виміру ('г' та 'шт').
        2. Існуючий продукт + Новий продукт (якого немає в моку БД).
        3. Перевірка агрегації загальної суми калорій Meal.
        """
        session_mock = AsyncMock()
        session_mock.add = MagicMock()

        mock_user = User(id=1, telegram_id=123)

        # У базі є тільки курка. Яйця - новий продукт.
        existing_chicken = Product(
            id=10,
            name="Курка",
            barcode="111",
            calories_per_100g=150.0,
            protein_per_100g=20.0,
            fat_per_100g=5.0,
            carbs_per_100g=0.0,
        )

        with patch.object(MealRepository, "get_user_by_tg_id", return_value=mock_user):
            mock_db_result = MagicMock()
            mock_db_result.scalars().all.return_value = [existing_chicken]
            session_mock.execute.return_value = mock_db_result

            items = [
                {
                    "name": "Курка",
                    "barcode": "111",
                    "weight": 200.0,
                    "cal": 300.0,
                    "prot": 40.0,
                    "fat": 10.0,
                    "carb": 0.0,
                },
                {
                    "name": "Яйце",
                    "barcode": "222",
                    "weight": 120.0,  # 2 шт по 60г
                    "cal": 186.0,
                    "prot": 15.6,
                    "fat": 13.2,
                    "carb": 1.2,
                },
            ]

            result = await MealRepository.save_calculated_items(
                123, items, session_mock
            )

            assert result["status"] == "success"
            assert result["total_calories"] == 486.0
            assert len(result["items"]) == 2

            # session.add мав бути викликаний 4 рази: Meal, Product(Яйце), MealItem(Курка), MealItem(Яйце)
            assert session_mock.add.call_count == 4

    @pytest.mark.asyncio
    async def test_get_item_and_product_data_success(self):
        """Перевіряє, що репозиторій коректно формує DTO (словник) із JOIN-запиту."""
        session_mock = AsyncMock()

        # Мокаємо моделі
        mock_meal_item = MealItem(
            meal_id=10,
            food_name="Сир",
            calculated_calories=100.0,
            calculated_protein=10.0,
            calculated_fat=5.0,
            calculated_carbs=2.0,
        )
        mock_product = Product(
            calories_per_100g=200.0,
            protein_per_100g=20.0,
            fat_per_100g=10.0,
            carbs_per_100g=4.0,
        )

        # Імітуємо повернення рядка з БД як ітерабельного об'єкта
        mock_row = MagicMock()
        mock_row.__iter__.return_value = iter([mock_meal_item, mock_product])

        mock_result = MagicMock()
        mock_result.first.return_value = mock_row
        session_mock.execute.return_value = mock_result

        result = await MealRepository.get_item_and_product_data(1, session_mock)

        assert result is not None
        assert result["meal_id"] == 10
        assert result["food_name"] == "Сир"
        assert result["old_cal"] == 100.0
        assert result["product_cal"] == 200.0

    @pytest.mark.asyncio
    async def test_get_item_and_product_data_not_found(self):
        """Перевіряє поведінку, якщо запис не знайдено (наприклад, видалено)."""
        session_mock = AsyncMock()

        mock_result = MagicMock()
        mock_result.first.return_value = None
        session_mock.execute.return_value = mock_result

        result = await MealRepository.get_item_and_product_data(999, session_mock)

        assert result is None

    @pytest.mark.asyncio
    async def test_apply_weight_update_executes_atomic_sql(self):
        """
        Перевіряє, чи репозиторій виконує рівно 2 атомарні UPDATE запити та 1 commit.
        Граничний випадок: від'ємні дельти (зменшення порції).
        """
        session_mock = AsyncMock()

        new_macros = {
            "weight": 50.0,
            "cal": 100.0,
            "prot": 10.0,
            "fat": 5.0,
            "carb": 2.0,
        }

        # Дельта від'ємна, бо ми зменшили вагу порції
        deltas = {"cal": -100.0, "prot": -10.0, "fat": -5.0, "carb": -2.0}

        await MealRepository.apply_weight_update(
            item_id=5,
            meal_id=10,
            new_item_macros=new_macros,
            deltas=deltas,
            session=session_mock,
        )

        # Перевіряємо, що було виконано рівно два запити (на MealItem та на Meal)
        assert session_mock.execute.call_count == 2

        # Перевіряємо, що транзакція була успішно зафіксована
        session_mock.commit.assert_called_once()
