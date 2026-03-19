import pytest
from unittest.mock import AsyncMock, MagicMock

from app.core.services.user_service import UserService
from app.core.services.analytics_service import AnalyticsService
from app.core.exceptions import DomainError


class TestUserService:
    @pytest.mark.asyncio
    async def test_update_calorie_goal_success(self):
        """Перевіряє успішне оновлення норми калорій."""
        mock_uow = AsyncMock()
        mock_user = MagicMock()
        mock_uow.users.get_by_telegram_id.return_value = mock_user

        await UserService.update_calorie_goal(mock_uow, 12345, 2500)

        assert mock_user.daily_calorie_goal == 2500

    @pytest.mark.asyncio
    async def test_update_calorie_goal_invalid(self):
        """Перевіряє жорстку бізнес-валідацію (не дає поставити 10 ккал або 50000 ккал)."""
        mock_uow = AsyncMock()
        mock_uow.users.get_by_telegram_id.return_value = MagicMock()

        with pytest.raises(DomainError) as exc:
            await UserService.update_calorie_goal(mock_uow, 12345, 10)  # Занадто мало
        assert str(exc.value) == "invalid_goal"

        with pytest.raises(DomainError) as exc:
            await UserService.update_calorie_goal(
                mock_uow, 12345, 99999
            )  # Занадто багато
        assert str(exc.value) == "invalid_goal"

    @pytest.mark.asyncio
    async def test_get_or_create_user_new(self):
        """Перевіряє правильне створення нового користувача."""
        mock_uow = AsyncMock()
        mock_uow.users.get_by_telegram_id.return_value = None
        mock_new_user = MagicMock(id=2, telegram_id=456, language_code="uk")
        mock_uow.users.create.return_value = mock_new_user

        user_dict, is_new = await UserService.get_or_create_user(mock_uow, {"id": 456})

        assert is_new is True
        assert user_dict["id"] == 2
        mock_uow.users.create.assert_called_once()


class TestAnalyticsService:
    @pytest.mark.asyncio
    async def test_get_daily_statistics_success(self):
        """Перевіряє правильність математики розрахунку прогрес-бару."""
        mock_uow = AsyncMock()
        mock_user = MagicMock(id=1, daily_calorie_goal=2000)
        mock_uow.users.get_by_telegram_id.return_value = mock_user

        # Імітуємо дані з БД (з'їв 1500 з 2000)
        mock_uow.meals.get_daily_totals.return_value = {
            "cal": 1500.0,
            "prot": 100.0,
            "fat": 50.0,
            "carb": 150.0,
        }

        stats = await AnalyticsService.get_daily_statistics(mock_uow, 12345)

        assert stats["has_meals"] is True
        assert stats["percent"] == 75  # 1500 / 2000 * 100
        assert stats["left_cal"] == 500.0
        assert stats["total_cal"] == 1500.0

    @pytest.mark.asyncio
    async def test_get_daily_statistics_over_limit(self):
        """Перевіряє безпечне відображення, якщо юзер переїв (захист від від'ємних значень)."""
        mock_uow = AsyncMock()
        mock_user = MagicMock(id=1, daily_calorie_goal=2000)
        mock_uow.users.get_by_telegram_id.return_value = mock_user

        # Юзер з'їв 2500 при нормі 2000
        mock_uow.meals.get_daily_totals.return_value = {
            "cal": 2500.0,
            "prot": 0.0,
            "fat": 0.0,
            "carb": 0.0,
        }

        stats = await AnalyticsService.get_daily_statistics(mock_uow, 12345)

        assert stats["percent"] == 100  # Прогрес-бар не може розірватися (>100%)
        assert stats["left_cal"] == 0.0  # Залишок не може бути мінусовим

    @pytest.mark.asyncio
    async def test_get_daily_statistics_user_not_found(self):
        """Перевіряє відмову, якщо юзера немає в БД (Fail Fast)."""
        mock_uow = AsyncMock()
        mock_uow.users.get_by_telegram_id.return_value = None

        with pytest.raises(DomainError) as exc:
            await AnalyticsService.get_daily_statistics(mock_uow, 999)
        assert str(exc.value) == "user_not_found"
