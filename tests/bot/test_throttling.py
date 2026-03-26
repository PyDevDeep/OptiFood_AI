from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.types import CallbackQuery, Message, User

from app.bot.middlewares.throttling import AntiSpamMiddleware, QuotaMiddleware
from app.core.constants import FREE_TIER_QUOTAS


@pytest.fixture
def mock_rate_limiter():
    """Мок для абстракції IRateLimiter."""
    return AsyncMock()


@pytest.fixture
def mock_quota_tracker():
    """Мок для абстракції IQuotaTracker."""
    return AsyncMock()


@pytest.fixture
def mock_handler():
    return AsyncMock(return_value="handler_called")


@pytest.fixture
def mock_message():
    """Генерує фейкове повідомлення від Telegram з порожніми вкладеннями."""
    msg = AsyncMock(spec=Message)
    msg.from_user = MagicMock(spec=User)
    msg.from_user.id = 123456789
    msg.photo = None
    msg.voice = None
    msg.audio = None
    msg.answer = AsyncMock()
    msg.answer_photo = AsyncMock()
    return msg


class TestAntiSpamMiddleware:
    @pytest.mark.asyncio
    async def test_antispam_allow(self, mock_rate_limiter, mock_handler, mock_message):
        """Перевіряє пропуск запиту, якщо блокування не встановлено."""
        # Імітуємо дозвіл від лімітера
        mock_rate_limiter.acquire.return_value = True
        middleware = AntiSpamMiddleware(rate_limiter=mock_rate_limiter)

        result = await middleware(
            mock_handler, mock_message, {"event_from_user": mock_message.from_user}
        )

        assert result == "handler_called"
        mock_rate_limiter.acquire.assert_called_once()
        mock_handler.assert_called_once()

    @pytest.mark.asyncio
    async def test_antispam_block(self, mock_rate_limiter, mock_handler, mock_message):
        """Перевіряє блокування флуду."""
        # Імітуємо блокування (ліміт вичерпано)
        mock_rate_limiter.acquire.return_value = False
        middleware = AntiSpamMiddleware(rate_limiter=mock_rate_limiter)

        result = await middleware(
            mock_handler, mock_message, {"event_from_user": mock_message.from_user}
        )

        # Мідлвар має тихо повернути None, щоб перервати ланцюг обробки
        assert result is None
        mock_handler.assert_not_called()

    @pytest.mark.asyncio
    async def test_antispam_ignore_callback(self, mock_rate_limiter, mock_handler):
        """Перевіряє, що антиспам не чіпає інші типи апдейтів (наприклад, кнопки)."""
        cb = AsyncMock(spec=CallbackQuery)
        cb.from_user = MagicMock()
        middleware = AntiSpamMiddleware(rate_limiter=mock_rate_limiter)

        result = await middleware(mock_handler, cb, {"event_from_user": cb.from_user})

        assert result == "handler_called"
        mock_rate_limiter.acquire.assert_not_called()


class TestQuotaMiddleware:
    @pytest.mark.asyncio
    async def test_quota_premium_bypass(
        self, mock_quota_tracker, mock_handler, mock_message
    ):
        """Перевіряє, що Premium-користувачі проходять без інкременту квоти."""
        middleware = QuotaMiddleware(quota_tracker=mock_quota_tracker)
        user_mock = MagicMock()
        user_mock.is_premium = True

        result = await middleware(mock_handler, mock_message, {"user": user_mock})

        assert result == "handler_called"
        mock_quota_tracker.increment.assert_not_called()

    @pytest.mark.asyncio
    async def test_quota_free_within_limits(
        self, mock_quota_tracker, mock_handler, mock_message
    ):
        """Перевіряє, що безкоштовний юзер в межах лімітів проходить далі."""
        # Імітуємо, що після цього запиту лічильник дорівнює 5
        mock_quota_tracker.increment.return_value = 5

        middleware = QuotaMiddleware(quota_tracker=mock_quota_tracker)
        user_mock = MagicMock()
        user_mock.is_premium = False

        result = await middleware(mock_handler, mock_message, {"user": user_mock})

        assert result == "handler_called"
        mock_quota_tracker.increment.assert_called_once()
        mock_handler.assert_called_once()

    @pytest.mark.asyncio
    async def test_quota_free_exceeds_limits(
        self, mock_quota_tracker, mock_handler, mock_message
    ):
        """Перевіряє блокування безкоштовного юзера, коли він перевищив квоту."""
        limit = FREE_TIER_QUOTAS["text"]
        # Імітуємо повернення лічильника, що перевищує ліміт
        mock_quota_tracker.increment.return_value = limit + 1

        middleware = QuotaMiddleware(quota_tracker=mock_quota_tracker)
        user_mock = MagicMock()
        user_mock.is_premium = False

        i18n_mock = MagicMock()
        i18n_mock.get.return_value = "Mocked translated string"

        result = await middleware(
            mock_handler, mock_message, {"user": user_mock, "i18n": i18n_mock}
        )

        # Мідлвар має перервати обробку (повернути None)
        assert result is None
        mock_handler.assert_not_called()

        # І повинен обов'язково відправити повідомлення з пропозицією купити преміум
        assert (
            mock_message.answer.call_count == 1
            or mock_message.answer_photo.call_count == 1
        )
