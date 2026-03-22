from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.types import CallbackQuery, Message, User

from app.bot.middlewares.throttling import AntiSpamMiddleware, QuotaMiddleware
from app.core.constants import FREE_TIER_QUOTAS


@pytest.fixture
def mock_redis():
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
    async def test_antispam_allow(self, mock_redis, mock_handler, mock_message):
        """Перевіряє пропуск запиту, якщо блокування не встановлено."""
        # Redis set(nx=True) повертає True, якщо ключ успішно створено
        mock_redis.set.return_value = True
        middleware = AntiSpamMiddleware(redis=mock_redis)

        result = await middleware(mock_handler, mock_message, {})

        assert result == "handler_called"
        mock_redis.set.assert_called_once()
        mock_handler.assert_called_once()

    @pytest.mark.asyncio
    async def test_antispam_block(self, mock_redis, mock_handler, mock_message):
        """Перевіряє блокування флуду (якщо ключ вже існує в Redis)."""
        # Redis set(nx=True) повертає None, якщо ключ вже існує (спам)
        mock_redis.set.return_value = None
        middleware = AntiSpamMiddleware(redis=mock_redis)

        result = await middleware(mock_handler, mock_message, {})

        # Мідлвар має тихо повернути None, щоб перервати ланцюг обробки
        assert result is None
        mock_handler.assert_not_called()

    @pytest.mark.asyncio
    async def test_antispam_ignore_callback(self, mock_redis, mock_handler):
        """Перевіряє, що антиспам не чіпає інші типи апдейтів (наприклад, кнопки)."""
        cb = AsyncMock(spec=CallbackQuery)
        middleware = AntiSpamMiddleware(redis=mock_redis)

        result = await middleware(mock_handler, cb, {})

        assert result == "handler_called"
        mock_redis.set.assert_not_called()


class TestQuotaMiddleware:
    @pytest.mark.asyncio
    async def test_quota_premium_bypass(self, mock_redis, mock_handler, mock_message):
        """Перевіряє, що Premium-користувачі проходять без перевірки лімітів Redis."""
        middleware = QuotaMiddleware(redis=mock_redis)
        user_mock = MagicMock()
        user_mock.is_premium = True

        result = await middleware(mock_handler, mock_message, {"user": user_mock})

        assert result == "handler_called"
        mock_redis.incr.assert_not_called()

    @pytest.mark.asyncio
    async def test_quota_free_within_limits(
        self, mock_redis, mock_handler, mock_message
    ):
        """Перевіряє, що безкоштовний юзер в межах лімітів проходить далі."""
        pipe_mock = AsyncMock()
        pipe_mock.__aenter__.return_value = pipe_mock
        pipe_mock.__aexit__.return_value = None

        # Для test_quota_free_within_limits:
        pipe_mock.execute.return_value = [5, True]
        # АБО для test_quota_free_exceeds_limits:
        # pipe_mock.execute.return_value = [limit + 1, True]

        # КРИТИЧНИЙ ФІКС: pipeline - це MagicMock, а не AsyncMock
        mock_redis.pipeline = MagicMock(return_value=pipe_mock)

        middleware = QuotaMiddleware(redis=mock_redis)
        user_mock = MagicMock()
        user_mock.is_premium = False

        result = await middleware(mock_handler, mock_message, {"user": user_mock})

        assert result == "handler_called"
        pipe_mock.incr.assert_called_once()
        mock_handler.assert_called_once()

    @pytest.mark.asyncio
    async def test_quota_free_exceeds_limits(
        self, mock_redis, mock_handler, mock_message
    ):
        """Перевіряє блокування безкоштовного юзера, коли він перевищив квоту."""
        limit = FREE_TIER_QUOTAS["text"]

        pipe_mock = AsyncMock()
        pipe_mock.__aenter__.return_value = pipe_mock
        pipe_mock.__aexit__.return_value = None

        # Для test_quota_free_within_limits:
        # pipe_mock.execute.return_value = [5, True]
        # АБО для test_quota_free_exceeds_limits:
        pipe_mock.execute.return_value = [limit + 1, True]

        # КРИТИЧНИЙ ФІКС: pipeline - це MagicMock, а не AsyncMock
        mock_redis.pipeline = MagicMock(return_value=pipe_mock)

        middleware = QuotaMiddleware(redis=mock_redis)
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
