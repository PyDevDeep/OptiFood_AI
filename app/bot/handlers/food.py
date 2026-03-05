import io
from typing import Any, Dict

from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import default_state
from aiogram.types import CallbackQuery, Message, User
from arq.connections import ArqRedis
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.states.food import EditWeightState, FoodLogState
from app.core.orchestrator.food_orchestrator import FoodOrchestrator

router = Router()

# ==========================================
# ОБРОБКА ВХІДНИХ ДАНИХ (PHOTO, TEXT, VOICE)
# ==========================================


@router.message(F.photo, StateFilter(default_state))
async def handle_food_photo(message: Message, bot: Bot, arq_pool: ArqRedis):
    # Явно перевіряємо photo та from_user для Pylance
    if not message.photo or not isinstance(message.from_user, User):
        return

    user_id: int = message.from_user.id
    status_msg = await message.reply("🔍 <b>Аналізую фото... (до 15 секунд)</b>")

    # Завантажуємо фото
    file_in_memory = io.BytesIO()
    await bot.download(message.photo[-1], destination=file_in_memory)
    image_bytes = file_in_memory.getvalue()

    await arq_pool.enqueue_job(
        "process_food_image_task",
        image_bytes=image_bytes,
        user_telegram_id=user_id,
        chat_id=message.chat.id,
        status_msg_id=status_msg.message_id,
    )


@router.message(F.text & ~F.text.startswith("/"), StateFilter(default_state))
async def handle_food_text(message: Message, arq_pool: ArqRedis):
    if not message.text or not isinstance(message.from_user, User):
        return

    user_id: int = message.from_user.id
    status_msg = await message.reply("🧠 <b>Аналізую твій запис...</b>")

    await arq_pool.enqueue_job(
        "process_food_text_task",
        text=message.text,
        user_telegram_id=user_id,
        chat_id=message.chat.id,
        status_msg_id=status_msg.message_id,
    )


@router.message(F.voice, StateFilter(default_state))
async def handle_food_voice(message: Message, bot: Bot, arq_pool: ArqRedis):
    if not message.voice or not isinstance(message.from_user, User):
        return

    user_id: int = message.from_user.id
    status_msg = await message.reply("🎧 <b>Слухаю повідомлення...</b>")

    file_in_memory = io.BytesIO()
    await bot.download(message.voice, destination=file_in_memory)
    voice_bytes = file_in_memory.getvalue()

    await arq_pool.enqueue_job(
        "process_food_voice_task",
        voice_bytes=voice_bytes,
        user_telegram_id=user_id,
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
    if (
        not callback.data
        or not isinstance(callback.message, Message)
        or not callback.from_user
    ):
        return

    parts = callback.data.split("_")
    action = parts[1] if len(parts) > 1 else None
    if not action:
        return

    if action == "custom":
        await callback.message.edit_text(
            "✍️ <b>Введи вагу в грамах (наприклад, 150):</b>"
        )
        return

    try:
        weight = float(action)
    except ValueError:
        return

    data = await state.get_data()
    product_info = data.get("product")

    if not product_info:
        await callback.answer("❌ Дані продукту втрачено.", show_alert=True)
        await state.clear()
        return

    await callback.message.edit_text("⏳ Зберігаю...")

    orchestrator = FoodOrchestrator()
    # Використовуємо callback.from_user.id, який ми перевірили вище
    result = await orchestrator.save_custom_weight_meal(
        callback.from_user.id, product_info, weight, session
    )

    if result.get("status") == "success":
        text = (
            f"✅ <b>Записано!</b>\n\n"
            f"🍏 <b>{result['product_name']}</b> ({weight}г)\n"
            f"🔥 {result['cal']} ккал | 🥩 {result['prot']}г | 🧈 {result['fat']}г | 🍞 {result['carb']}г"
        )
        await callback.message.edit_text(text)
    else:
        await callback.message.edit_text("❌ Помилка при збереженні.")

    await state.clear()


@router.message(StateFilter(FoodLogState.waiting_for_weight), F.text)
async def process_custom_barcode_weight_text(
    message: Message, state: FSMContext, session: AsyncSession
):
    if not message.text or not isinstance(message.from_user, User):
        return

    try:
        weight = float(message.text.replace(",", ".").strip())
    except ValueError:
        await message.reply("❌ Введи коректне число (наприклад, 150).")
        return

    data = await state.get_data()
    product_info = data.get("product")

    if not product_info:
        await message.reply("❌ Помилка: дані продукту втрачено.")
        await state.clear()
        return

    orchestrator = FoodOrchestrator()
    result = await orchestrator.save_custom_weight_meal(
        message.from_user.id, product_info, weight, session
    )

    if result.get("status") == "success":
        msg_text = (
            f"✅ <b>Записано!</b>\n\n"
            f"🍏 <b>{result.get('product_name')}</b> ({weight}г)\n"
            f"🔥 {result.get('cal')} ккал | 🥩 {result.get('prot')}г"
        )
        await message.reply(msg_text)
    else:
        await message.reply("❌ Помилка при збереженні.")

    await state.clear()


@router.callback_query(F.data.startswith("edit_"))
async def process_edit_meal_button(callback: CallbackQuery, state: FSMContext):
    if not callback.data or not isinstance(callback.message, Message):
        return

    parts = callback.data.split("_")
    try:
        item_id = int(parts[-1])
    except (ValueError, IndexError):
        return

    await state.update_data(edit_item_id=item_id)
    await state.set_state(EditWeightState.waiting_for_new_weight)

    await callback.message.reply("✍️ <b>Введи нову вагу (грами):</b>")
    await callback.answer()


@router.message(StateFilter(EditWeightState.waiting_for_new_weight), F.text)
async def process_edit_meal_weight_text(
    message: Message, state: FSMContext, session: AsyncSession
):
    if not message.text:
        return

    try:
        new_weight = float(message.text.replace(",", ".").strip())
    except ValueError:
        await message.reply("❌ Введи число (наприклад, 250).")
        return

    data = await state.get_data()
    item_id = data.get("edit_item_id")

    if not item_id:
        await message.reply("❌ Помилка: не знайдено продукт.")
        await state.clear()
        return

    orchestrator = FoodOrchestrator()
    result = await orchestrator.update_meal_item_weight(item_id, new_weight, session)

    if result.get("status") == "success":
        await message.reply(
            f"✅ Вагу <b>{result['food_name']}</b> змінено на {new_weight}г!\n"
            f"Тепер це 🔥 {result['new_cal']} ккал."
        )
    else:
        await message.reply("❌ Не вдалося оновити вагу.")

    await state.clear()
