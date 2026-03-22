import logging

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message
from aiogram_i18n import I18nContext  # <-- КРИТИЧНО: ДОДАНО ІМПОРТ

from app.config import settings
from app.core.exceptions import DomainError
from app.infrastructure.database.uow import UnitOfWork
from app.core.services.user_service import UserService

admin_router = Router()
logger = logging.getLogger(__name__)


@admin_router.message(Command("give_premium"))
async def give_premium_cmd(
    message: Message,
    command: CommandObject,
    i18n: I18nContext,
    user_service: UserService,  # <-- Інжектуємо сюди
):
    if not message.from_user:
        return
    logger.info(
        f"Admin command triggered. User ID: {message.from_user.id}. "
        f"Configured admins: {settings.ADMIN_IDS}"
    )

    if message.from_user.id not in settings.ADMIN_IDS:
        return

    args = command.args.split() if command.args else []
    target_id = None
    target_username = None

    try:
        if message.reply_to_message:
            reply_user = message.reply_to_message.from_user
            if not reply_user:
                return await message.answer(i18n.get("admin-err-no-user"))
            if reply_user.is_bot:
                return await message.answer(i18n.get("admin-err-bot-premium"))
            if len(args) != 1:
                return await message.answer(i18n.get("admin-err-format-reply"))

            target_id = reply_user.id
            days = int(args[0])

        else:
            if len(args) != 2:
                return await message.answer(i18n.get("admin-err-format-manual"))

            target_ident = args[0]
            days = int(args[1])

            if target_ident.startswith("@"):
                target_username = target_ident.lstrip("@")
            elif target_ident.isdigit():
                target_id = int(target_ident)
            else:
                return await message.answer(i18n.get("admin-err-invalid-id"))

    except ValueError:
        return await message.answer(i18n.get("admin-err-invalid-days"))

    try:
        new_premium_date = await user_service.give_premium(
            days=days, target_id=target_id, target_username=target_username
        )

        ident_str = f"@{target_username}" if target_username else str(target_id)

        # Передаємо змінні у Fluent
        await message.answer(
            i18n.get(
                "admin-success-premium",
                ident_str=ident_str,
                date=new_premium_date.strftime("%Y-%m-%d"),
            )
        )
    except DomainError:
        return await message.answer(i18n.get("admin-err-user-not-found"))
