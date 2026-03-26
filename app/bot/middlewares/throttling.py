import logging
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware
from aiogram.types import (
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
    TelegramObject,
)
from aiogram.types import (
    User as TgUser,  # Явний імпорт типу з aiogram
)
from aiogram_i18n import I18nContext

from app.config import settings
from app.core.constants import ANTI_SPAM_RATE_LIMIT, FREE_TIER_QUOTAS
from app.core.ports.cache import IQuotaTracker, IRateLimiter  # DIP: Тільки абстракції

logger = logging.getLogger(__name__)


class AntiSpamMiddleware(BaseMiddleware):
    """Жорсткий захист від флуду. Відкидає запити без відповіді."""

    def __init__(self, rate_limiter: IRateLimiter):
        self.rate_limiter = rate_limiter

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        if not isinstance(event, Message):
            return await handler(event, data)

        # ВИПРАВЛЕННЯ PYLANCE: Явна типізація Optional
        tg_user: TgUser | None = event.from_user
        if not tg_user:
            return await handler(event, data)

        user_id = tg_user.id
        key = f"spam_lock:{user_id}"
        ttl = max(1, round(ANTI_SPAM_RATE_LIMIT))

        # Делегація абстракції
        allowed = await self.rate_limiter.acquire(key=key, limit=1, window_seconds=ttl)

        if not allowed:
            logger.warning(f"Anti-spam triggered for user {user_id}")
            return

        return await handler(event, data)


class QuotaMiddleware(BaseMiddleware):
    """Бізнес-логіка підписок. Рахує споживання і блокує Free-юзерів при перевищенні."""

    def __init__(self, quota_tracker: IQuotaTracker):
        self.quota_tracker = quota_tracker

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        if not isinstance(event, Message) or not event.from_user:
            return await handler(event, data)

        user_id = event.from_user.id

        if user_id in settings.ADMIN_IDS:
            return await handler(event, data)

        db_user = data.get("user")
        if db_user and getattr(db_user, "is_premium", False):
            return await handler(event, data)

        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

        if event.photo:
            content_type = "photo"
        elif event.voice or event.audio:
            content_type = "voice"
        else:
            content_type = "text"

        limit = FREE_TIER_QUOTAS.get(content_type, 0)
        key = f"quota:{user_id}:{today}:{content_type}"

        # ВИПРАВЛЕННЯ RUFF: Делегація логіки Redis абстрактному порту
        current_usage = await self.quota_tracker.increment(key=key, ttl_seconds=86400)

        if current_usage > limit:
            logger.info(f"User {user_id} exceeded FREE tier limit for {content_type}")

            i18n: I18nContext | None = data.get("i18n")
            if not i18n:
                logger.error(
                    "КРИТИЧНА ПОМИЛКА: I18nContext відсутній у QuotaMiddleware"
                )
                return

            caption_text = i18n.get("quota-exceeded", limit=limit)
            btn_text = i18n.get("kb-buy-premium")

            premium_kb = InlineKeyboardMarkup(
                inline_keyboard=[
                    [InlineKeyboardButton(text=btn_text, url=settings.PREMIUM_URL)]
                ]
            )

            photo_path = "app/assets/images/premium_upsell.jpg"

            try:
                # Динамічне читання файлу в момент виконання
                await event.answer_photo(
                    photo=FSInputFile(photo_path),
                    caption=caption_text,
                    reply_markup=premium_kb,
                )
            except Exception as e:
                # Жорсткий фолбек: якщо файлу немає або I/O помилка, відправляємо текст
                logger.warning(f"Не вдалося відправити premium_upsell.jpg: {e}")
                await event.answer(text=caption_text, reply_markup=premium_kb)

            return  # Блокуємо подальше виконання хендлерів

        return await handler(event, data)
