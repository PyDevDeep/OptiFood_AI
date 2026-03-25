# СТВОРИТИ: app/bot/middlewares/i18n.py

from typing import Any

from aiogram.types import TelegramObject
from aiogram_i18n.managers import BaseManager

from app.config import settings
from app.schemas.user import UserDTO


class UserLanguageManager(BaseManager):
    """
    Читає локаль з UserDTO, інжектованого UserContextMiddleware.

    ВАЖЛИВО: Цей middleware МУСИТЬ реєструватися після UserContextMiddleware,
    інакше data["user"] ще не існує і завжди повертається default_locale.

    Правильна сигнатура get_locale: (event, data) — позиційні аргументи,
    НЕ kwargs. BaseManager передає їх саме так.
    """

    async def get_locale(
        self, event: TelegramObject, data: dict[str, Any]
    ) -> str:
        user: UserDTO | None = data.get("user")
        if user and user.language_code:
            return user.language_code
        return settings.DEFAULT_LOCALE

    async def set_locale(
        self, locale: str, event: TelegramObject, data: dict[str, Any]
    ) -> None:
        # Персистентне збереження відбувається в process_language_selection
        # через user_service.update_language(). При наступному апдейті
        # get_locale() вже прочитає нову локаль з UserDTO (з БД).
        pass