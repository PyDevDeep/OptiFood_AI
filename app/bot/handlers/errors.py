import logging
import traceback

import sentry_sdk
from aiogram import Router, types

from app.config import settings

logger = logging.getLogger(__name__)
router = Router()


@router.errors()
async def global_error_handler(event: types.ErrorEvent):
    """Логує помилки, які сталися під час обробки хендлерів."""
    logger.error(
        f"Помилка при обробці апдейту {event.update.update_id}: {event.exception}"
    )
    logger.error(traceback.format_exc())

    if settings.SENTRY_DSN:
        sentry_sdk.capture_exception(event.exception)

    if event.update.message:
        await event.update.message.answer(
            "⚙️ Сталася технічна помилка. Ми вже працюємо над її виправленням."
        )
