import logging
from collections.abc import Awaitable, Callable
from typing import Any

from aiogram.types import Message, TelegramObject

logger = logging.getLogger(__name__)


async def command_state_clear_middleware(
    handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
    event: TelegramObject,
    data: dict[str, Any],
) -> Any:
    """Clear the FSM state whenever a bot command is received."""
    if isinstance(event, Message) and event.text and event.text.startswith("/"):
        state = data.get("state")
        if state:
            current_state = await state.get_state()
            if current_state:
                user_id = event.from_user.id if event.from_user else "unknown"
                logger.info(
                    f"Auto-clearing state {current_state} for user {user_id} due to command"
                )
                await state.clear()

    return await handler(event, data)
