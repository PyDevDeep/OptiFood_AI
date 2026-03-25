from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject

from app.bot.keyboards.inline import get_language_keyboard
from app.schemas.user import UserDTO


class OnboardingMiddleware(BaseMiddleware):
    """
    Глобальний Gatekeeper. Блокує будь-яку взаємодію з ботом, 
    поки користувач не обере мову в системі.
    """
    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
       # Читаємо імунний прапорець замість мутабельного user.language_code
        needs_onboarding = data.get("needs_onboarding", False)

        # Якщо онбординг не потрібен — пропускаємо далі
        if not needs_onboarding:
            return await handler(event, data)

        # Перевіряємо, чи це дозволені дії для неонбордженого юзера
        is_start_cmd = isinstance(event, Message) and event.text and event.text.startswith("/start")
        is_lang_cb = isinstance(event, CallbackQuery) and event.data and event.data.startswith("set_lang_")

        if is_start_cmd or is_lang_cb:
            return await handler(event, data)

        # Блокуємо флоу. Віддаємо примусове меню.
        prompt = "🌍 Please select your language / Будь ласка, оберіть мову:"
        markup = get_language_keyboard()

        if isinstance(event, Message):
            await event.answer(prompt, reply_markup=markup)
        elif isinstance(event, CallbackQuery):
            if isinstance(event.message, Message):
                await event.message.answer(prompt, reply_markup=markup)
            await event.answer()

        # Зупиняємо ланцюг виконання (не викликаємо handler)
        return