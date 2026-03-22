import logging
import traceback

import sentry_sdk
from aiogram import Router, types
from aiogram_i18n import I18nContext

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
        i18n = I18nContext.get_current()

        if i18n:
            error_msg = i18n.get("error-internal-error")
        else:
            # I18nContext відсутній — це означає що сам I18nMiddleware впав.
            # Хардкод тут є свідомим last-resort: якщо система локалізації
            # недоступна, ми не можемо використати її для повідомлення про це.
            # Логуємо як ERROR щоб Sentry зафіксував цей аномальний стан.
            logger.error(
                "КРИТИЧНА ПОМИЛКА: I18nContext відсутній у global_error_handler. "
                "Можливо, I18nMiddleware не зареєстровано або впало при старті."
            )
            error_msg = "⚙️ Internal error. Please try again later."

        await event.update.message.answer(error_msg)
