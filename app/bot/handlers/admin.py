from datetime import datetime, timedelta, timezone

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from app.config import settings  # Переконайся, що ADMIN_IDS є в налаштуваннях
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
    if target_id:
        user = await uow.users.get_by_telegram_id(target_id)
    elif target_username:
        user = await uow.users.get_by_username(
            target_username
        )  # Метод має бути в репозиторії
    else:
        user = None

    if not user:
        return await message.answer("❌ Користувача не знайдено в базі.")

    # 4. Логіка нарахування
    now = datetime.now(timezone.utc)
    base_date = (
        user.premium_until if (user.premium_until and user.premium_until > now) else now
    )
    # СТВОРЮЄМО ЛОКАЛЬНУ ЗМІННУ ДЛЯ ТИПІЗАТОРА
    new_premium_date = base_date + timedelta(days=days)
    user.premium_until = new_premium_date

    await uow.commit()

    ident_str = f"@{user.username}" if user.username else str(user.telegram_id)
    # ВИКОРИСТОВУЄМО ЛОКАЛЬНУ ЗМІННУ ЗАМІСТЬ ПОЛЯ МОДЕЛІ
    await message.answer(
        f"✅ Користувачу {ident_str} видано преміум до {new_premium_date.strftime('%Y-%m-%d')}"
    )
