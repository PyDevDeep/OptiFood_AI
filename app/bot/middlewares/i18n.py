from typing import Any

from aiogram.types import TelegramObject
from aiogram_i18n.managers import BaseManager

from app.config import settings
from app.schemas.user import UserDTO


class UserLanguageManager(BaseManager):
    """Resolve the active locale from the injected UserDTO."""

    async def get_locale(
        self, event: TelegramObject, user: UserDTO | None = None, **kwargs: Any
    ) -> str:
        """Return the user's stored locale or fall back to the default."""
        if user and user.language_code:
            return user.language_code
        return settings.DEFAULT_LOCALE

    async def set_locale(self, locale: str, **kwargs: Any) -> None:
        """No-op: locale updates are persisted via UserService, not here."""
        pass
