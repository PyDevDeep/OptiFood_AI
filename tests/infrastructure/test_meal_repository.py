from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.infrastructure.database.models import Meal, MealItem, Product, User
from app.infrastructure.database.repositories.meal_repository import MealRepository


class TestMealRepository:
    @pytest.mark.asyncio
    async def test_save_parsed_items_user_not_found(self):
        """Перевіряє переривання транзакції, якщо користувача немає в БД."""
        session_mock = AsyncMock()
        session_mock.add = MagicMock()

        with patch.object(MealRepository, "get_user_by_tg_id", return_value=None):
            result = await MealRepository.save_parsed_items(999999, [], session_mock)

            assert result["status"] == "error"
            assert result["message"] == "user_not_found"
            session_mock.add.assert_not_called()

    @pytest.mark.asyncio
    async def test_save_parsed_items_complex_logic(self):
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
                {  # Існуючий продукт (грами)
                    "name": "Курка",
                    "barcode": "111",
                    "amount": 200.0,
                    "unit": "г",
                    "calories_per_100g": 150.0,
                    "protein_per_100g": 20.0,
                    "fat_per_100g": 5.0,
                    "carbs_per_100g": 0.0,
                },
                {  # Новий продукт (штуки) - 2 яйця по 60 грамів = 120г
                    "name": "Яйце",
                    "barcode": "222",
                    "amount": 2.0,
                    "unit": "шт",
                    "grams_per_unit": 60.0,
                    "calories_per_100g": 155.0,
                    "protein_per_100g": 13.0,
                    "fat_per_100g": 11.0,
                    "carbs_per_100g": 1.0,
                },
            ]

            result = await MealRepository.save_parsed_items(123, items, session_mock)

            assert result["status"] == "success"

            # Математика Курки (200г = множник 2.0): cal = 300.0
            # Математика Яєць (120г = множник 1.2): cal = 186.0
            # Загальні калорії: 486.0
            assert result["total_calories"] == 486.0
            assert len(result["items"]) == 2

            # Перевіряємо яйця (другий ітем)
            egg_item = result["items"][1]
            assert egg_item["weight"] == 120.0  # 2 шт * 60 г
            assert egg_item["cal"] == 186.0  # 155 * 1.2

            # session.add мав бути викликаний 4 рази: Meal, Product(Яйце), MealItem(Курка), MealItem(Яйце)
            assert session_mock.add.call_count == 4

    @pytest.mark.asyncio
    async def test_update_item_weight_recalculation(self):
        """
        Перевірка найкритичнішого місця: віднімання старих макросів і додавання нових.
        """
        session_mock = AsyncMock()
        session_mock.add = MagicMock()

        # Імітуємо існуючий стан у БД
        mock_product = Product(
            id=1,
            calories_per_100g=200.0,
            protein_per_100g=10.0,
            fat_per_100g=10.0,
            carbs_per_100g=10.0,
        )
        # Старий MealItem був на 100г (200 ккал)
        mock_meal_item = MealItem(
            id=5,
            meal_id=1,
            product_id=1,
            grams=100.0,
            calculated_calories=200.0,
            calculated_protein=10.0,
            calculated_fat=10.0,
            calculated_carbs=10.0,
        )
        # Meal містить ще якийсь продукт на 100 ккал, тому загальна сума зараз 300 ккал
        mock_meal = Meal(
            id=1,
            total_calories=300.0,
            total_protein=15.0,
            total_fat=15.0,
            total_carbs=15.0,
        )

        # Мокаємо row.tuple(), який повертає sqlalchemy після JOIN
        mock_row = MagicMock()
        mock_row.tuple.return_value = (mock_meal_item, mock_product, mock_meal)

        mock_result = MagicMock()
        mock_result.first.return_value = mock_row
        session_mock.execute.return_value = mock_result

        # Виконуємо дію: змінюємо вагу зі 100г на 250г
        result = await MealRepository.update_item_weight(
            item_id=5, new_weight=250.0, session=session_mock
        )

        assert result["status"] == "success"

        # Нові калорії для ітему: 200 ккал * 2.5 = 500 ккал
        assert mock_meal_item.calculated_calories == 500.0

        # Загальні калорії Meal: 300 (було) - 200 (старий ітем) + 500 (новий ітем) = 600 ккал
        assert mock_meal.total_calories == 600.0
        assert mock_meal.total_protein == 30.0  # 15 - 10 + (10 * 2.5)

        # Перевіряємо чи транзакція зафіксована
        session_mock.commit.assert_called_once()
