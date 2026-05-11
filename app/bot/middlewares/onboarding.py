from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject

from app.bot.keyboards.inline import get_language_keyboard
from app.schemas.user import UserDTO


class OnboardingMiddleware(BaseMiddleware):
    """Global gatekeeper — blocks all interactions until the user selects a language."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        """Pass through if language is set; otherwise prompt the user to select one."""
        user: UserDTO | None = data.get("user")

        # No user or language already chosen — let the request through
        if not user or user.language_code:
            return await handler(event, data)

        is_start_cmd = isinstance(event, Message) and event.text and event.text.startswith("/start")
        is_lang_cb = (
            isinstance(event, CallbackQuery) and event.data and event.data.startswith("set_lang_")
        )

        if is_start_cmd or is_lang_cb:
            return await handler(event, data)

        # Block any other actions
        prompt = "🌍 Please select your language / Будь ласка, оберіть мову:"
        markup = get_language_keyboard()

        if isinstance(event, Message):
            await event.answer(prompt, reply_markup=markup)
        elif isinstance(event, CallbackQuery):
            if isinstance(event.message, Message):
                await event.message.answer(prompt, reply_markup=markup)
            await event.answer()

        return
