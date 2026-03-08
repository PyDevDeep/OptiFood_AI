import asyncio
import io

from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import default_state
from aiogram.types import CallbackQuery, Message, User
from aiogram_i18n import I18nContext
from arq.connections import ArqRedis
from arq.jobs import JobStatus
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.keyboards.inline import (
    get_edit_item_weight_keyboard,
    get_edit_meal_keyboard,
)
from app.bot.states.food import EditWeightState, FoodLogState
from app.core.orchestrator.food_orchestrator import FoodOrchestrator
from app.core.services.nutrition_service import NutritionService
from app.infrastructure.database.repositories.meal_repository import MealRepository

router = Router()


async def watchdog_task(
    bot: Bot, chat_id: int, message_id: int, job, i18n: I18nContext, timeout: int = 30
):
    """Слідкує за виконанням задачі. Якщо воркер не впорався за таймаут - інформує користувача."""
    await asyncio.sleep(timeout)
    try:
        status = await job.status()
        if status != JobStatus.complete:
            await bot.edit_message_text(
                chat_id=chat_id, message_id=message_id, text=i18n.get("status-timeout")
            )
    except Exception:
        # Повідомлення вже видалено воркером (успіх) або його видалив сам користувач
        pass


# ==========================================
# ОБРОБКА ВХІДНИХ ДАНИХ (PHOTO, TEXT, VOICE)
# ==========================================


@router.message(F.photo)
async def handle_food_photo(
    message: Message, bot: Bot, arq_pool: ArqRedis, state: FSMContext, i18n: I18nContext
):
    """Приймає фото, завантажує його в пам'ять і передає воркеру."""
    if not message.photo or not isinstance(message.from_user, User):
        return

    # Автоматично скидаємо будь-який завислий стан (запобігає "пасткам FSM")
    await state.clear()

    # 🎯 Отримуємо мову клієнта (за замовчуванням "uk")
    user_language = message.from_user.language_code or "uk"

    status_msg = await message.reply(i18n.get("status-analyzing-photo"))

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
            watchdog_task(
                bot, message.chat.id, status_msg.message_id, job, i18n, timeout=30
            )
        )


@router.message(F.text & ~F.text.startswith("/"), StateFilter(default_state))
async def handle_food_text(
    message: Message, bot: Bot, arq_pool: ArqRedis, state: FSMContext, i18n: I18nContext
):
    """Приймає текст і передає його воркеру для парсингу."""
    if not message.text or not isinstance(message.from_user, User):
        return

    user_language = message.from_user.language_code or "uk"

    status_msg = await message.reply(i18n.get("status-analyzing-text"))

    job = await arq_pool.enqueue_job(
        "process_food_text_task",
        text=message.text,
        user_telegram_id=message.from_user.id,
        chat_id=message.chat.id,
        status_msg_id=status_msg.message_id,
        user_language=user_language,
    )
    if job:
        asyncio.create_task(
            watchdog_task(
                bot, message.chat.id, status_msg.message_id, job, i18n, timeout=15
            )
        )


@router.message(F.voice)
async def handle_food_voice(
    message: Message, bot: Bot, arq_pool: ArqRedis, state: FSMContext, i18n: I18nContext
):
    """Приймає голос, завантажує і передає на транскрибацію воркеру."""
    if not message.voice or not isinstance(message.from_user, User):
        return

    # Автоматично скидаємо будь-який завислий стан
    await state.clear()

    user_language = message.from_user.language_code or "uk"
    status_msg = await message.reply(i18n.get("status-listening-voice"))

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
            watchdog_task(
                bot, message.chat.id, status_msg.message_id, job, i18n, timeout=45
            )
        )


# ==========================================
# ОБРОБКА КНОПОК ТА СТАНІВ (FSM)
# ==========================================


@router.callback_query(F.data.startswith("weight_"), FoodLogState.waiting_for_weight)
async def process_weight_selection(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession, i18n: I18nContext
):
    """Обробляє вибір ваги (кнопки 100г, 200г або 'інша')."""
    if not callback.data or not isinstance(callback.message, Message):
        return

    action = callback.data.split("_")[1]
    if action == "custom":
        await callback.message.edit_text(i18n.get("weight-prompt"))
        return

    try:
        weight = float(action)
    except ValueError:
        return

    data = await state.get_data()
    product_info = data.get("product")

    if not product_info:
        await callback.answer(i18n.get("data-lost"), show_alert=True)
        await state.clear()
        return

    calc = NutritionService.calculate_custom_weight(product_info, weight)
    result = await MealRepository.save_custom_weight_meal(
        callback.from_user.id, product_info, calc, session
    )

    if result.get("status") == "success":
        # Використовуємо i18n з передачею всіх макросів як змінних
        text = i18n.get(
            "save-success-detailed",
            name=result["product_name"],
            weight=weight,
            cal=result["cal"],
            prot=result["prot"],
            fat=result["fat"],
            carb=result["carb"],
        )
        await callback.message.edit_text(text)
    else:
        await callback.message.edit_text(i18n.get("save-error"))

    await state.clear()


@router.message(FoodLogState.waiting_for_weight, F.text)
async def process_custom_weight_text(
    message: Message, state: FSMContext, session: AsyncSession, i18n: I18nContext
):
    """Обробляє ручне введення ваги текстом."""
    if not message.text or not message.from_user:
        return

    try:
        weight = float(message.text.replace(",", ".").strip())
    except (ValueError, AttributeError):
        await message.reply(i18n.get("weight-invalid"))
        return

    data = await state.get_data()
    product_info = data.get("product")

    if not isinstance(product_info, dict):
        await message.reply(i18n.get("data-lost"))
        await state.clear()
        return

    # Викликаємо сервіс для математики і репозиторій для збереження
    calc = NutritionService.calculate_custom_weight(product_info, weight)
    result = await MealRepository.save_custom_weight_meal(
        message.from_user.id, product_info, calc, session
    )

    if result.get("status") == "success":
        # Використовуємо короткий i18n ключ
        await message.reply(
            i18n.get(
                "save-success-short", name=result.get("product_name"), weight=weight
            )
        )
    else:
        await message.reply(i18n.get("save-error"))


@router.callback_query(F.data.startswith("edit_weight_"))
async def process_edit_meal_button(
    callback: CallbackQuery, state: FSMContext, i18n: I18nContext
):
    """Запускає процес редагування ваги, показуючи клавіатуру швидкого вибору."""
    if not callback.data or not isinstance(callback.message, Message):
        return

    item_id = int(callback.data.split("_")[-1])
    await state.update_data(edit_item_id=item_id)
    await state.set_state(EditWeightState.waiting_for_new_weight)

    user_language = callback.from_user.language_code or "uk"

    # Замість простого тексту відправляємо клавіатуру з вибором
    await callback.message.reply(
        i18n.get("edit-weight-prompt"),
        reply_markup=get_edit_item_weight_keyboard(locale=user_language),
    )
    await callback.answer()


@router.callback_query(
    F.data.startswith("ew_val_"), StateFilter(EditWeightState.waiting_for_new_weight)
)
async def process_edit_weight_selection(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession, i18n: I18nContext
):
    """Обробляє натискання на кнопки зі швидкою вагою."""
    if not callback.data or not isinstance(callback.message, Message):
        return

    action = callback.data.split("_")[-1]

    # Якщо натиснули "Інша вага" - просто просимо ввести текст
    if action == "custom":
        await callback.message.edit_text(i18n.get("weight-prompt"))
        return

    try:
        new_weight = float(action)
    except ValueError:
        return

    data = await state.get_data()
    item_id = data.get("edit_item_id")

    if not isinstance(item_id, int):
        await callback.answer(i18n.get("edit-not-found"), show_alert=True)
        await state.clear()
        return

    result = await NutritionService.update_item_weight(item_id, new_weight, session)

    if result.get("status") == "success":
        await callback.message.edit_text(
            i18n.get("edit-success", name=result["food_name"], weight=new_weight)
        )
    else:
        await callback.message.edit_text(i18n.get("edit-error"))

    await state.clear()


@router.callback_query(
    F.data == "ew_cancel", StateFilter(EditWeightState.waiting_for_new_weight)
)
async def process_edit_weight_cancel(
    callback: CallbackQuery, state: FSMContext, i18n: I18nContext
):
    """Обробка кнопки 'Скасувати'."""
    await state.clear()
    if isinstance(callback.message, Message):
        # Видаляємо повідомлення з кнопками, щоб не засмічувати чат
        await callback.message.delete()

    # Показуємо спливаюче повідомлення (Toast) про скасування
    await callback.answer(i18n.get("cancel-success"))


@router.message(EditWeightState.waiting_for_new_weight, F.text)
async def process_edit_meal_weight_text(
    message: Message, state: FSMContext, session: AsyncSession, i18n: I18nContext
):
    """Оновлює вагу ітема в базі через Orchestrator."""
    if not message.text:
        return

    try:
        new_weight = float(message.text.replace(",", ".").strip())
    except (ValueError, AttributeError):
        # 🎯 SMART FALLBACK: Якщо користувач ввів не число (наприклад, передумав і надіслав новий текст з їжею),
        # скидаємо стан і передаємо повідомлення у головний парсер
        await state.clear()
        await message.reply(i18n.get("weight-invalid"))
        return

    data = await state.get_data()
    item_id = data.get("edit_item_id")

    if not isinstance(item_id, int):
        await message.reply(i18n.get("edit-not-found"))
        await state.clear()
        return

    result = await NutritionService.update_item_weight(item_id, new_weight, session)

    if result.get("status") == "success":
        await message.reply(
            i18n.get("edit-success", name=result["food_name"], weight=new_weight)
        )
    else:
        await message.reply(i18n.get("edit-error"))

    await state.clear()
