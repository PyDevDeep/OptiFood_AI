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
        # Рекомендується прокинути I18n через DI, але як швидке вирішення:
        # i18n_core доступний глобально, або отримуємо з data.
        # За умови що I18nContext є в data або ContextVar
        from aiogram_i18n import I18nContext

        i18n = I18nContext.get_current()
        error_msg = i18n.get("error-internal_error") if i18n else "⚙️ Error."
        await event.update.message.answer(error_msg)
