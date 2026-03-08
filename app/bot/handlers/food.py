import asyncio
import io

from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import default_state
from aiogram.types import CallbackQuery, Message, User
from aiogram_i18n import I18nContext
from celery.result import AsyncResult
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.keyboards.inline import (
    get_edit_item_weight_keyboard,
    get_edit_meal_keyboard,
)
from app.bot.states.food import EditWeightState, FoodLogState
from app.core.services.nutrition_service import NutritionService
from app.infrastructure.database.repositories.meal_repository import MealRepository
from app.utils.formatter import TelegramFormatter
from app.worker.tasks import (
    process_food_image_task,
    process_food_text_task,
    process_food_voice_task,
)

router = Router()


async def watchdog_task(
    bot: Bot,
    chat_id: int,
    message_id: int,
    task_id: str,
    i18n: I18nContext,
    timeout: int = 30,
):
    """Слідкує за Celery-задачею, забирає сирі дані і формує UI."""
    task = AsyncResult(task_id)
    elapsed = 0

    # Асинхронний поллінг результату Celery
    while not task.ready() and elapsed < timeout:
        await asyncio.sleep(1)
        elapsed += 1

    await bot.delete_message(chat_id, message_id)

    if not task.ready():
        await bot.send_message(chat_id, i18n.get("status-timeout"))
        return

    result = task.result  # Отримуємо чистий dict від воркера

    if result.get("status") == "success":
        # Форматуємо текст тут, у контексті бота!
        response_text = TelegramFormatter.format_meal_response(result, i18n)

        added_items_for_kb = [
            {"id": item["id"], "name": item["name"]} for item in result["items"]
        ]
        keyboard = get_edit_meal_keyboard(added_items_for_kb, locale=i18n.locale)

        await bot.send_message(
            chat_id=chat_id, text=response_text, reply_markup=keyboard
        )
    elif result.get("status") == "barcode_found":
        # Специфічна обробка штрих-коду
        product_info = result["product"]
        text = i18n.get(
            "barcode-found",
            name=product_info["name"],
            brand=product_info.get("brand", "AI"),
            cal=product_info["calories_per_100g"],
            prot=product_info["protein_per_100g"],
        )
        # Клавіатуру для ваги імпортуй і додай сюди, якщо вона є у твоєму inline.py
        await bot.send_message(chat_id, text)
    else:
        # Форматуємо помилку
        error_text = TelegramFormatter.format_meal_response(result, i18n)
        await bot.send_message(chat_id=chat_id, text=error_text)


# ==========================================
# ОБРОБКА ВХІДНИХ ДАНИХ (PHOTO, TEXT, VOICE)
# ==========================================


@router.message(F.photo)
async def handle_food_photo(
    message: Message, bot: Bot, state: FSMContext, i18n: I18nContext
):
    """Приймає фото, завантажує його в пам'ять і передає Celery-воркеру."""
    if not message.photo or not isinstance(message.from_user, User):
        return

    await state.clear()
    user_language = message.from_user.language_code or "uk"
    status_msg = await message.reply(i18n.get("status-analyzing-photo"))

    file_in_memory = io.BytesIO()
    await bot.download(message.photo[-1], destination=file_in_memory)
    image_bytes = file_in_memory.getvalue()

    # Виклик Celery-таски
    task = process_food_image_task.delay(
        image_bytes, message.from_user.id, user_language
    )  # type: ignore

    asyncio.create_task(
        watchdog_task(
            bot, message.chat.id, status_msg.message_id, task.id, i18n, timeout=30
        )
    )


@router.message(F.text & ~F.text.startswith("/"), StateFilter(default_state))
async def handle_food_text(
    message: Message, bot: Bot, state: FSMContext, i18n: I18nContext
):
    """Приймає текст і передає його Celery-воркеру для парсингу."""
    if not message.text or not isinstance(message.from_user, User):
        return

    user_language = message.from_user.language_code or "uk"
    status_msg = await message.reply(i18n.get("status-analyzing-text"))

    # Виклик Celery-таски
    task = process_food_text_task.delay(
        message.text, message.from_user.id, user_language
    )  # type: ignore

    asyncio.create_task(
        watchdog_task(
            bot, message.chat.id, status_msg.message_id, task.id, i18n, timeout=15
        )
    )


@router.message(F.voice)
async def handle_food_voice(
    message: Message, bot: Bot, state: FSMContext, i18n: I18nContext
):
    """Приймає голос, завантажує і передає на транскрибацію Celery-воркеру."""
    if not message.voice or not isinstance(message.from_user, User):
        return

    await state.clear()
    user_language = message.from_user.language_code or "uk"
    status_msg = await message.reply(i18n.get("status-listening-voice"))

    file_in_memory = io.BytesIO()
    await bot.download(message.voice, destination=file_in_memory)
    voice_bytes = file_in_memory.getvalue()

    # Виклик Celery-таски
    task = process_food_voice_task.delay(
        voice_bytes, message.from_user.id, user_language
    )  # type: ignore

    asyncio.create_task(
        watchdog_task(
            bot, message.chat.id, status_msg.message_id, task.id, i18n, timeout=45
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

    calc = NutritionService.calculate_custom_weight(product_info, weight)
    result = await MealRepository.save_custom_weight_meal(
        message.from_user.id, product_info, calc, session
    )

    if result.get("status") == "success":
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
        await callback.message.delete()

    await callback.answer(i18n.get("cancel-success"))


@router.message(EditWeightState.waiting_for_new_weight, F.text)
async def process_edit_meal_weight_text(
    message: Message, state: FSMContext, session: AsyncSession, i18n: I18nContext
):
    """Оновлює вагу ітема в базі."""
    if not message.text:
        return

    try:
        new_weight = float(message.text.replace(",", ".").strip())
    except (ValueError, AttributeError):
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
