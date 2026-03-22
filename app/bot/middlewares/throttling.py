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

# Кешуємо перевірку файлу при старті програми,
# щоб не смикати жорсткий диск на КОЖНЕ повідомлення
PHOTO_EXISTS = os.path.exists(PREMIUM_UPSELL_PHOTO_PATH)


class AntiSpamMiddleware(BaseMiddleware):
    """Жорсткий захист від флуду. Відкидає запити без відповіді, щоб не спамити API Telegram."""

    def __init__(self, redis: Redis):
        self.redis = redis

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        # Відсікаємо все, що не є Message (наприклад, CallbackQuery)
        if not isinstance(event, Message):
            return await handler(event, data)

        # Захист від помилки "NoneType" (наприклад, повідомлення з каналів не мають from_user)
        if not event.from_user:
            return await handler(event, data)

        user_id = event.from_user.id
        key = f"spam_lock:{user_id}"

        # SET NX (Not eXists) EX (Expire). Якщо ключ вже є - поверне False.
        # Це атомарна операція в Redis, працює блискавично.
        lock_acquired = await self.redis.set(
            key, "locked", ex=int(ANTI_SPAM_RATE_LIMIT) or 1, nx=True
        )

        if not lock_acquired:
            logger.warning(f"Anti-spam triggered for user {user_id}")
            # Просто ігноруємо апдейт, щоб не перенавантажувати бота відповідями на спам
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
        # Відсікаємо все, що не є Message (наприклад, CallbackQuery)
        if not isinstance(event, Message):
            return await handler(event, data)

        # Захист від помилки "NoneType" (наприклад, повідомлення з каналів не мають from_user)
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
        current_usage = await self.redis.incr(key)

        if current_usage == 1:
            await self.redis.expire(key, 86400)

        if current_usage > limit:
            logger.info(f"User {user_id} exceeded FREE tier limit for {content_type}")

            # Дістаємо i18n з контексту, який поклав I18nMiddleware
            i18n: I18nContext | None = data.get("i18n")
            if not i18n:
                logger.error(
                    "КРИТИЧНА ПОМИЛКА: I18nContext відсутній у QuotaMiddleware"
                )
                return

            caption_text = i18n.get("quota-exceeded", limit=limit)
            btn_text = i18n.get("kb-buy-premium")

            premium_url = settings.PREMIUM_URL
            premium_kb = InlineKeyboardMarkup(
                inline_keyboard=[[InlineKeyboardButton(text=btn_text, url=premium_url)]]
            )

            if PHOTO_EXISTS:
                await event.answer_photo(
                    photo=FSInputFile(PREMIUM_UPSELL_PHOTO_PATH),
                    caption=caption_text,
                    reply_markup=premium_kb,
                )
            else:
                await event.answer(caption_text, reply_markup=premium_kb)

            return  # БЛОКУЄМО виконання хендлера

        return await handler(event, data)
