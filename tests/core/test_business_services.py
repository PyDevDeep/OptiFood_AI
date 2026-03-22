from unittest.mock import AsyncMock, MagicMock

import pytest

from app.core.exceptions import DomainError
from app.core.services.analytics_service import AnalyticsService
from app.core.services.user_service import UserService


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
        """Перевіряє жорстку бізнес-валідацію."""
        mock_uow = AsyncMock()
        mock_uow.users.get_by_telegram_id.return_value = MagicMock()

        with pytest.raises(DomainError) as exc:
            await UserService.update_calorie_goal(mock_uow, 12345, 10)
        assert str(exc.value) == "invalid_goal"


class TestAnalyticsService:
    @pytest.mark.asyncio
    async def test_get_daily_statistics_success(self):
        """Перевіряє правильність математики розрахунку прогрес-бару."""
        mock_uow = AsyncMock()
        # КРИТИЧНО: Додаємо timezone="UTC"
        mock_user = MagicMock(id=1, daily_calorie_goal=2000, timezone="UTC")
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
        assert stats["percent"] == 75
        assert stats["left_cal"] == 500.0

    @pytest.mark.asyncio
    async def test_get_daily_statistics_over_limit(self):
        """Перевіряє захист від від'ємних значень."""
        mock_uow = AsyncMock()
        # КРИТИЧНО: Додаємо timezone="UTC"
        mock_user = MagicMock(id=1, daily_calorie_goal=2000, timezone="UTC")
        mock_uow.users.get_by_telegram_id.return_value = mock_user

        mock_uow.meals.get_daily_totals.return_value = {
            "cal": 2500.0,
            "prot": 0.0,
            "fat": 0.0,
            "carb": 0.0,
        }

        stats = await AnalyticsService.get_daily_statistics(mock_uow, 12345)

        assert stats["percent"] == 100
        assert stats["left_cal"] == 0.0

    @pytest.mark.asyncio
    async def test_get_daily_statistics_user_not_found(self):
        """Перевіряє відмову, якщо юзера немає в БД."""
        mock_uow = AsyncMock()
        mock_uow.users.get_by_telegram_id.return_value = None

        with pytest.raises(DomainError) as exc:
            await AnalyticsService.get_daily_statistics(mock_uow, 999)
        assert str(exc.value) == "user_not_found"
