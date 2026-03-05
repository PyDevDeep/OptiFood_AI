import io

from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import default_state
from aiogram.types import CallbackQuery, Message
from arq.connections import ArqRedis
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.keyboards.inline import get_edit_meal_keyboard, get_weight_keyboard
from app.bot.states.food import EditWeightState, FoodLogState
from app.core.orchestrator.food_orchestrator import FoodOrchestrator

router = Router()


@router.message(F.photo, StateFilter(default_state))
async def handle_food_photo(
    message: Message,
    bot: Bot,
    arq_pool: ArqRedis,  # Отримуємо пул ARQ
):
    if not message.photo or not message.from_user:
        return

    status_msg = await message.reply(
        "🔍 <b>Аналізую фото... (це може зайняти до 15 секунд)</b>"
    )

    # Завантажуємо фото в пам'ять
    file_in_memory = io.BytesIO()
    await bot.download(message.photo[-1], destination=file_in_memory)
    image_bytes = file_in_memory.getvalue()

    # Відправляємо задачу в чергу ARQ
    await arq_pool.enqueue_job(
        "process_food_image_task",
        image_bytes=image_bytes,
        user_telegram_id=message.from_user.id,
        chat_id=message.chat.id,
        status_msg_id=status_msg.message_id,
    )


@router.message(F.text & ~F.text.startswith("/"), StateFilter(default_state))
async def handle_food_text(
    message: Message,
    bot: Bot,
    session: AsyncSession,
    arq_pool: ArqRedis,  # ДОДАНО: отримуємо пул черги ARQ (який ми прокинули в main.py)
):
    if not message.text or not message.from_user:
        return

    # Відправляємо швидку відповідь користувачу
    status_msg = await message.reply(
        "🧠 <b>Аналізую твій запис... (це може зайняти кілька секунд)</b>"
    )

    # ДОДАНО: Відправляємо задачу в чергу ARQ і миттєво звільняємо Event Loop бота
    # Передаємо всі необхідні дані, щоб воркер міг сам відповісти користувачу
    await arq_pool.enqueue_job(
        "process_food_text_task",
        text=message.text,
        user_telegram_id=message.from_user.id,
        chat_id=message.chat.id,
        status_msg_id=status_msg.message_id,
    )


@router.message(F.voice, StateFilter(default_state))
async def handle_food_voice(
    message: Message,
    bot: Bot,
    arq_pool: ArqRedis,  # Отримуємо пул ARQ
):
    if not message.voice or not message.from_user:
        return

    status_msg = await message.reply(
        "🎧 <b>Слухаю твоє повідомлення... (це може зайняти кілька секунд)</b>"
    )

    # Завантажуємо аудіо в пам'ять (це швидко, тому залишаємо в хендлері)
    file_in_memory = io.BytesIO()
    await bot.download(message.voice, destination=file_in_memory)
    voice_bytes = file_in_memory.getvalue()

    # Відправляємо байти в чергу ARQ
    await arq_pool.enqueue_job(
        "process_food_voice_task",
        voice_bytes=voice_bytes,
        user_telegram_id=message.from_user.id,
        chat_id=message.chat.id,
        status_msg_id=status_msg.message_id,
    )


# ==========================================
# ОБРОБКА КНОПОК ТА СТАНІВ (FSM)
# ==========================================
@router.callback_query(
    F.data.startswith("weight_"), StateFilter(FoodLogState.waiting_for_weight)
)
async def process_barcode_weight_selection(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession
):
    """Обробляє натискання на кнопку вибору ваги для знайденого штрих-коду."""
    # Guard clauses для статичної типізації та безпеки
    if not callback.data or not isinstance(callback.message, Message):
        return

    parts = callback.data.split("_")
    action = parts[1] if len(parts) > 1 else None

    if not action:
        return

    if action == "custom":
        await callback.message.edit_text(
            "✍️ <b>Введи вагу в грамах (наприклад, 150):</b>"
        )
        # Залишаємось у стані, чекаємо текстового вводу
        return

    try:
        weight = float(action)
    except ValueError:
        return

    # Дістаємо дані продукту, які воркер дбайливо поклав у Redis
    data = await state.get_data()
    product_info = data.get("product")

    if not product_info:
        await callback.answer("❌ Помилка: дані продукту втрачено.", show_alert=True)
        await state.clear()
        return

    await callback.message.edit_text("⏳ Зберігаю...")

    orchestrator = FoodOrchestrator()
    result = await orchestrator.save_custom_weight_meal(
        callback.from_user.id, product_info, weight, session
    )

    if result.get("status") == "success":
        text = (
            f"✅ <b>Записано у щоденник!</b>\n\n"
            f"🍏 <b>{result['product_name']}</b> ({weight}г)\n"
            f"   🔥 {result['cal']} ккал | 🥩 {result['prot']}г | 🧈 {result['fat']}г | 🍞 {result['carb']}г"
        )
        await callback.message.edit_text(text)
    else:
        await callback.message.edit_text("❌ Виникла помилка при збереженні.")

    await state.clear()


@router.callback_query(F.data.startswith("edit_meal_"))
async def process_edit_meal_button(callback: CallbackQuery, state: FSMContext):
    """Обробляє натискання на кнопку 'Змінити вагу' біля розпізнаного продукту."""
    # Guard clauses
    if not callback.data or not isinstance(callback.message, Message):
        return

    parts = callback.data.split("_")
    if len(parts) < 3:
        return

    try:
        item_id = int(parts[2])
    except ValueError:
        return

    # Зберігаємо ID запису в FSM і переводимо користувача у стан очікування нової ваги
    await state.update_data(edit_item_id=item_id)
    await state.set_state(EditWeightState.waiting_for_new_weight)

    await callback.message.reply(
        "✍️ <b>Введи нову вагу в грамах (тільки цифри, наприклад: 250):</b>"
    )
    await callback.answer()
