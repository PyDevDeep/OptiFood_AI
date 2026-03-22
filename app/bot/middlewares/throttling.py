import logging
import os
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
from aiogram_i18n import I18nContext
from redis.asyncio import Redis

from app.config import settings
from app.core.constants import ANTI_SPAM_RATE_LIMIT, FREE_TIER_QUOTAS

logger = logging.getLogger(__name__)

PREMIUM_UPSELL_PHOTO_PATH = os.path.join(
    "app", "assets", "images", "premium_upsell.jpg"
)
PHOTO_EXISTS = os.path.exists(PREMIUM_UPSELL_PHOTO_PATH)


class AntiSpamMiddleware(BaseMiddleware):
    """Жорсткий захист від флуду. Відкидає запити без відповіді."""

    def __init__(self, redis: Redis):
        self.redis = redis

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        if not isinstance(event, Message):
            return await handler(event, data)

        if not event.from_user:
            return await handler(event, data)

        user_id = event.from_user.id
        key = f"spam_lock:{user_id}"

        # ФІКС: max(1, round(...)) замість int(...) or 1
        # int(0.5) → 0 → falsy → TTL ставав би 1 замість коректного значення.
        # round() зберігає семантику float-конфігу, max(1) захищає від нуля.
        ttl = max(1, round(ANTI_SPAM_RATE_LIMIT))

        lock_acquired = await self.redis.set(key, "locked", ex=ttl, nx=True)

        if not lock_acquired:
            logger.warning(f"Anti-spam triggered for user {user_id}")
            return

        return await handler(event, data)


class QuotaMiddleware(BaseMiddleware):
    """Бізнес-логіка підписок. Рахує споживання і блокує Free-юзерів при перевищенні."""

    def __init__(self, redis: Redis):
        self.redis = redis

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        if not isinstance(event, Message):
            return await handler(event, data)

        if not event.from_user:
            return await handler(event, data)

        user_id = event.from_user.id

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

        # ФІКС: атомарний pipeline замість двох окремих операцій.
        # Оригінал: incr() + окремий expire() — якщо процес впав між ними,
        # ключ залишається в Redis назавжди без TTL (memory leak).
        # Pipeline з transaction=True виконує обидві команди атомарно.
        # expire() при повторних викликах просто оновлює TTL — це нешкідливо.
        async with self.redis.pipeline(transaction=True) as pipe:
            await pipe.incr(key)
            await pipe.expire(key, 86400)
            current_usage, _ = await pipe.execute()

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

            if PHOTO_EXISTS:
                await event.answer_photo(
                    photo=FSInputFile(PREMIUM_UPSELL_PHOTO_PATH),
                    caption=caption_text,
                    reply_markup=premium_kb,
                )
            else:
                await event.answer(caption_text, reply_markup=premium_kb)

            return

        return await handler(event, data)
