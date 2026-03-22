from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message
from aiogram_i18n import I18nContext  # <-- КРИТИЧНО: ДОДАНО ІМПОРТ

from app.config import settings
from app.core.exceptions import DomainError
from app.infrastructure.database.uow import UnitOfWork

admin_router = Router()


@admin_router.message(Command("give_premium"))
async def give_premium_cmd(
    message: Message,
    command: CommandObject,
    uow: UnitOfWork,
    i18n: I18nContext,  # <-- ІНЖЕКЦІЯ ЗАЛЕЖНОСТІ
):
    if not message.from_user:
        return
    print(
        f"!!! АДМІНКА ТРИГЕРНУЛАСЬ. Мій ID: {message.from_user.id}. Список адмінів: {settings.ADMIN_IDS}"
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
        from app.core.services.user_service import UserService

        new_premium_date = await UserService.give_premium(
            uow, days=days, target_id=target_id, target_username=target_username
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
