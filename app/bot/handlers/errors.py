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
    """Log errors that occurred during handler processing."""
    logger.error(
        f"Error processing update {event.update.update_id}: {event.exception}"
    )
    logger.error(traceback.format_exc())

    if settings.SENTRY_DSN:
        sentry_sdk.capture_exception(event.exception)

    if event.update.message:
        i18n = I18nContext.get_current()

        if i18n:
            try:
                error_msg = i18n.get("error-internal-error")
            except Exception as i18n_error:
                # i18n itself failed (e.g. KeyError: 'en') — use a plain fallback
                logger.error(
                    f"CRITICAL: I18nContext failed while handling error: {i18n_error}"
                )
                error_msg = "⚙️ Internal error. Please try again later."
        else:
            logger.error(
                "CRITICAL: I18nContext missing in global_error_handler. "
                "I18nMiddleware may not be registered or failed at startup."
            )
            error_msg = "⚙️ Internal error. Please try again later."

        await event.update.message.answer(error_msg)
