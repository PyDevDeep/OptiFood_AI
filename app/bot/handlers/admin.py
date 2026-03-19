from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from app.config import settings  # Переконайся, що ADMIN_IDS є в налаштуваннях
from app.core.exceptions import DomainError
from app.infrastructure.database.uow import UnitOfWork

admin_router = Router()


@admin_router.message(Command("give_premium"))
async def give_premium_cmd(message: Message, command: CommandObject, uow: UnitOfWork):
    # Фільтрація адміна (краще винести в окремий Middleware або Filter, але для початку піде)
    # 1. ПЕРЕВІРКА НА ІСНУВАННЯ ВІДПРАВНИКА
    if not message.from_user:
        return
    print(
        f"!!! АДМІНКА ТРИГЕРНУЛАСЬ. Мій ID: {message.from_user.id}. Список адмінів: {settings.ADMIN_IDS}"
    )
    # 2. Фільтрація адміна
    if message.from_user.id not in settings.ADMIN_IDS:
        return

    # Захист від порожніх аргументів
    args = command.args.split() if command.args else []

    target_id = None
    target_username = None

    try:
        # 1. Сценарій: Reply
        if message.reply_to_message:
            reply_user = message.reply_to_message.from_user

            # ЯВНА ПЕРЕВІРКА НА NONE (Лінтер тепер заспокоїться)
            if not reply_user:
                return await message.answer(
                    "❌ Неможливо визначити користувача з цього повідомлення."
                )

            if reply_user.is_bot:
                return await message.answer("❌ Не можна видати преміум боту.")

            if len(args) != 1:
                return await message.answer("❌ Формат при реплаї: /give_premium [дні]")

            target_id = reply_user.id
            days = int(args[0])

        # 2. Сценарій: Ручний ввід
        else:
            if len(args) != 2:
                return await message.answer(
                    "❌ Формат: /give_premium [ID або @username] [дні]"
                )

            target_ident = args[0]
            days = int(args[1])

            if target_ident.startswith("@"):
                target_username = target_ident.lstrip("@")
            elif target_ident.isdigit():
                target_id = int(target_ident)
            else:
                return await message.answer("❌ Некоректний ідентифікатор.")

    except ValueError:
        return await message.answer("❌ Кількість днів має бути цілим числом.")

    # 3. Витягуємо юзера (Один блок замість дублювання)
    try:
        from app.core.services.user_service import UserService

        new_premium_date = await UserService.give_premium(
            uow, days=days, target_id=target_id, target_username=target_username
        )

        ident_str = f"@{target_username}" if target_username else str(target_id)
        await message.answer(
            f"✅ Користувачу {ident_str} видано преміум до {new_premium_date.strftime('%Y-%m-%d')}"
        )
    except DomainError:
        return await message.answer("❌ Користувача не знайдено в базі.")
