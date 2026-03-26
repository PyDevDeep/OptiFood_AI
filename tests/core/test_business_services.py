from datetime import timezone
from unittest.mock import AsyncMock, MagicMock, patch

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

        user_service = UserService(mock_uow)
        await user_service.update_calorie_goal(12345, 2500)

        assert mock_user.daily_calorie_goal == 2500

    @pytest.mark.asyncio
    async def test_update_calorie_goal_invalid(self):
        """Перевіряє жорстку бізнес-валідацію."""
        mock_uow = AsyncMock()
        mock_uow.users.get_by_telegram_id.return_value = MagicMock()

        # НОВЕ: Ініціалізуємо сервіс
        user_service = UserService(mock_uow)

        with pytest.raises(DomainError) as exc:
            await user_service.update_calorie_goal(12345, 10)
        assert str(exc.value) == "invalid_goal"


class TestAnalyticsService:
    @pytest.mark.asyncio
    @patch("app.core.services.analytics_service.ZoneInfo")
    async def test_get_statistics_day_success(self, mock_zoneinfo):
        """Перевіряє правильність математики розрахунку денного прогрес-бару."""
        mock_zoneinfo.return_value = timezone.utc
        mock_uow = AsyncMock()
        mock_user = MagicMock(id=1, daily_calorie_goal=2000, timezone="UTC")
        mock_uow.users.get_by_telegram_id.return_value = mock_user

        # Оновлено ім'я методу та додано fiber/alcohol
        mock_uow.meals.get_period_totals.return_value = {
            "cal": 1500.0,
            "prot": 100.0,
            "fat": 50.0,
            "carb": 150.0,
            "fiber": 20.0,
            "alcohol": 0.0,
        }

        analytics_service = AnalyticsService(mock_uow)
        # Оновлено виклик
        stats = await analytics_service.get_statistics(12345, period="day")

        assert stats["has_meals"] is True
        assert stats["percent"] == 75
        assert stats["left_cal"] == 500.0
        assert stats["net_carb"] == 130.0  # 150 carb - 20 fiber

    @pytest.mark.asyncio
    @patch("app.core.services.analytics_service.ZoneInfo")
    async def test_get_statistics_over_limit(self, mock_zoneinfo):
        """Перевіряє захист від від'ємних значень при перевищенні ліміту."""
        mock_zoneinfo.return_value = timezone.utc
        mock_uow = AsyncMock()
        mock_user = MagicMock(id=1, daily_calorie_goal=2000, timezone="UTC")
        mock_uow.users.get_by_telegram_id.return_value = mock_user

        mock_uow.meals.get_period_totals.return_value = {
            "cal": 2500.0,
            "prot": 0.0,
            "fat": 0.0,
            "carb": 0.0,
            "fiber": 0.0,
            "alcohol": 0.0,
        }

        analytics_service = AnalyticsService(mock_uow)
        stats = await analytics_service.get_statistics(12345, period="day")

        assert stats["percent"] == 100
        assert stats["left_cal"] == 0.0

    @pytest.mark.asyncio
    async def test_get_statistics_user_not_found(self):
        """Перевіряє відмову, якщо юзера немає в БД."""
        mock_uow = AsyncMock()
        mock_uow.users.get_by_telegram_id.return_value = None

        analytics_service = AnalyticsService(mock_uow)

        with pytest.raises(DomainError) as exc:
            await analytics_service.get_statistics(999, period="day")
        assert str(exc.value) == "user_not_found"
