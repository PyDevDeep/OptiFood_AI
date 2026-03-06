import asyncio
import io

from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import default_state
from aiogram.types import CallbackQuery, Message, User
from arq.connections import ArqRedis
from arq.jobs import JobStatus
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.keyboards.inline import get_edit_meal_keyboard
from app.bot.states.food import EditWeightState, FoodLogState
from app.core.orchestrator.food_orchestrator import FoodOrchestrator

router = Router()


async def watchdog_task(
    bot: Bot, chat_id: int, message_id: int, job, timeout: int = 30
):
    """Слідкує за виконанням задачі. Якщо воркер не впорався за таймаут - інформує користувача."""
    await asyncio.sleep(timeout)
    try:
        status = await job.status()
        if status != JobStatus.complete:
            await bot.edit_message_text(
                chat_id=chat_id,
                message_id=message_id,
                text="⏳ <b>Система перевантажена або сталася помилка.</b>\nТвій запит оброблявся занадто довго. Будь ласка, спробуй ще раз пізніше.",
            )
    except Exception:
        # Повідомлення вже видалено воркером (успіх) або його видалив сам користувач
        pass


# ==========================================
# ОБРОБКА ВХІДНИХ ДАНИХ (PHOTO, TEXT, VOICE)
# ==========================================


@router.message(F.photo)  # Прибрали StateFilter(default_state)
async def handle_food_photo(
    message: Message, bot: Bot, arq_pool: ArqRedis, state: FSMContext
):
    """Приймає фото, завантажує його в пам'ять і передає воркеру."""
    if not message.photo or not isinstance(message.from_user, User):
        return

    # Автоматично скидаємо будь-який завислий стан
    await state.clear()

    # 🎯 Беремо мову клієнта (за замовчуванням "uk")
    user_language = message.from_user.language_code or "uk"

    status_msg = await message.reply("🔍 <b>Аналізую фото... (до 15 секунд)</b>")

    file_in_memory = io.BytesIO()
    await bot.download(message.photo[-1], destination=file_in_memory)
    image_bytes = file_in_memory.getvalue()

    job = await arq_pool.enqueue_job(
        "process_food_image_task",
        image_bytes=image_bytes,
        user_telegram_id=message.from_user.id,
        chat_id=message.chat.id,
        status_msg_id=status_msg.message_id,
        user_language=user_language,
    )
    if job:
        asyncio.create_task(
            watchdog_task(bot, message.chat.id, status_msg.message_id, job, timeout=30)
        )


@router.message(F.text & ~F.text.startswith("/"))
async def handle_food_text(
    message: Message, bot: Bot, arq_pool: ArqRedis, state: FSMContext
):
    """Приймає текст і передає його воркеру для парсингу."""
    if not message.text or not isinstance(message.from_user, User):
        return

    status_msg = await message.reply("🧠 <b>Аналізую твій запис...</b>")

    job = await arq_pool.enqueue_job(
        "process_food_text_task",
        text=message.text,
        user_telegram_id=message.from_user.id,
        chat_id=message.chat.id,
        status_msg_id=status_msg.message_id,
    )
    if job:
        asyncio.create_task(
            watchdog_task(bot, message.chat.id, status_msg.message_id, job, timeout=15)
        )


@router.message(F.voice)  # Прибрали StateFilter(default_state)
async def handle_food_voice(
    message: Message, bot: Bot, arq_pool: ArqRedis, state: FSMContext
):
    """Приймає голос, завантажує і передає на транскрибацію воркеру."""
    if not message.voice or not isinstance(message.from_user, User):
        return

    # Автоматично скидаємо будь-який завислий стан
    await state.clear()
    # 🎯 Отримуємо мову користувача
    user_language = message.from_user.language_code or "uk"

    status_msg = await message.reply("🎧 <b>Слухаю повідомлення...</b>")

    file_in_memory = io.BytesIO()
    await bot.download(message.voice, destination=file_in_memory)
    voice_bytes = file_in_memory.getvalue()

    job = await arq_pool.enqueue_job(
        "process_food_voice_task",
        voice_bytes=voice_bytes,
        user_telegram_id=message.from_user.id,
        chat_id=message.chat.id,
        status_msg_id=status_msg.message_id,
        user_language=user_language,
    )
    if job:
        asyncio.create_task(
            watchdog_task(bot, message.chat.id, status_msg.message_id, job, timeout=45)
        )


# ==========================================
# ОБРОБКА КНОПОК ТА СТАНІВ (FSM)
# ==========================================


@router.callback_query(F.data.startswith("weight_"), FoodLogState.waiting_for_weight)
async def process_weight_selection(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession
):
    """Обробляє вибір ваги (кнопки 100г, 200г або 'інша')."""
    if not callback.data or not isinstance(callback.message, Message):
        return

    action = callback.data.split("_")[1]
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
        await callback.answer("❌ Дані втрачено.", show_alert=True)
        await state.clear()
        return

    orchestrator = FoodOrchestrator()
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
        await callback.message.edit_text("❌ Помилка збереження.")

    await state.clear()


@router.message(FoodLogState.waiting_for_weight, F.text)
async def process_custom_weight_text(
    message: Message, state: FSMContext, session: AsyncSession
):
    """Обробляє ручне введення ваги текстом."""
    # ПЕРЕВІРКА 1: Перевірка на None для тексту повідомлення
    if not message.text or not message.from_user:
        return

    try:
        weight = float(message.text.replace(",", ".").strip())
    except (ValueError, AttributeError):
        await message.reply("❌ Введи коректне число.")
        return

    data = await state.get_data()
    product_info = data.get("product")

    # ПЕРЕВІРКА 2: Type Guard для product_info перед передачею в оркестратор
    if not isinstance(product_info, dict):
        await message.reply("❌ Помилка: дані продукту втрачено.")
        await state.clear()
        return

    orchestrator = FoodOrchestrator()
    result = await orchestrator.save_custom_weight_meal(
        message.from_user.id, product_info, weight, session
    )

    if result.get("status") == "success":
        await message.reply(
            f"✅ Записано: <b>{result.get('product_name')}</b> ({weight}г)"
        )
    else:
        await message.reply("❌ Помилка збереження.")

    await state.clear()


@router.callback_query(F.data.startswith("edit_weight_"))
async def process_edit_meal_button(callback: CallbackQuery, state: FSMContext):
    """Запускає процес редагування ваги існуючого запису."""
    if not callback.data or not isinstance(callback.message, Message):
        return

    item_id = int(callback.data.split("_")[-1])
    await state.update_data(edit_item_id=item_id)
    await state.set_state(EditWeightState.waiting_for_new_weight)

    await callback.message.reply("✍️ <b>Введи нову вагу (грами):</b>")
    await callback.answer()


@router.message(EditWeightState.waiting_for_new_weight, F.text)
async def process_edit_meal_weight_text(
    message: Message, state: FSMContext, session: AsyncSession
):
    """Оновлює вагу ітема в базі через Orchestrator."""
    # ПЕРЕВІРКА 3: Перевірка тексту для replace
    if not message.text:
        return

    try:
        new_weight = float(message.text.replace(",", ".").strip())
    except (ValueError, AttributeError):
        await message.reply("❌ Введи число.")
        return

    data = await state.get_data()
    item_id = data.get("edit_item_id")

    # ПЕРЕВІРКА 4: Type Guard для item_id перед передачею (очікуємо int)
    if not isinstance(item_id, int):
        await message.reply("❌ Не вдалося знайти запис для редагування.")
        await state.clear()
        return

    orchestrator = FoodOrchestrator()
    result = await orchestrator.update_meal_item_weight(item_id, new_weight, session)

    if result.get("status") == "success":
        await message.reply(
            f"✅ Оновлено: <b>{result['food_name']}</b> тепер {new_weight}г"
        )
    else:
        await message.reply("❌ Не вдалося оновити.")

    await state.clear()
