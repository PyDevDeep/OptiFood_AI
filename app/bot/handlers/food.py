import asyncio
import io

from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import default_state
from aiogram.types import CallbackQuery, Message, User
from aiogram_i18n import I18nContext

from app.bot.keyboards.inline import (
    get_edit_item_weight_keyboard,
    get_edit_meal_keyboard,
    get_weight_keyboard,
)
from app.bot.states.food import EditWeightState, FoodLogState
from app.core.constants import TASK_TIMEOUT_PHOTO, TASK_TIMEOUT_TEXT, TASK_TIMEOUT_VOICE
from app.core.exceptions import DomainError
from app.core.services.media_service import MediaService
from app.core.services.nutrition_service import NutritionService
from app.core.services.task_service import TaskService
from app.infrastructure.database.uow import UnitOfWork
from app.utils.formatter import TelegramFormatter, UIBuilder

router = Router()


async def watchdog_task(
    bot: Bot,
    chat_id: int,
    message_id: int,
    task_id: str,
    i18n: I18nContext,
    state: FSMContext,
    timeout: int = 30,
):
    """Слідкує за Celery-задачею, забирає сирі дані і формує UI."""
    try:  # Додано відступ (indentation)
        elapsed = 0
        result = None

        while elapsed < timeout:
            result = await TaskService.get_task_result(task_id)
            if result is not None:
                break
            await asyncio.sleep(1)
            elapsed += 1

        # Безпечне видалення
        try:
            await bot.delete_message(chat_id, message_id)
        except Exception:
            pass

        if result is None:
            await bot.send_message(chat_id, i18n.get("status-timeout"))
            return

        status = result.get("status")

        if status == "error":
            error_code = result.get("message", "unknown_error")
            text = i18n.get(f"error-{error_code}", default=i18n.get("save-error"))
            await bot.send_message(chat_id=chat_id, text=text)

        elif status == "barcode_found":
            product_info = result["product"]
            display_name = product_info.get("name") or i18n.get(
                "fallback-unknown-product"
            )
            display_brand = product_info.get("brand") or i18n.get("fallback-brand-ai")

            text = i18n.get(
                "barcode-found",
                name=display_name,
                brand=display_brand,
                cal=product_info["calories_per_100g"],
                prot=product_info["protein_per_100g"],
                fat=product_info["fat_per_100g"],
                carb=product_info["carbs_per_100g"],
            )

            await state.update_data(product=product_info)
            await state.set_state(FoodLogState.waiting_for_weight)

            default_w = product_info.get("default_weight", 100.0)
            keyboard = get_weight_keyboard(default_weight=default_w, locale=i18n.locale)
            await bot.send_message(chat_id, text, reply_markup=keyboard)

        else:
            # Передаємо ВЕСЬ DTO (result), який містить meal_id, total_calories та items
            text, keyboard = UIBuilder.build_success_meal_response(
                result, i18n
            )
            await bot.send_message(chat_id, text, reply_markup=keyboard)

    except Exception:
        # Логування помилки було б доречним тут (logging.error(e))
        pass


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
    user_language = i18n.locale
    status_msg = await message.reply(i18n.get("status-analyzing-photo"))

    file_in_memory = io.BytesIO()
    await bot.download(message.photo[-1], destination=file_in_memory)
    # Віддаємо збереження сервісу
    file_path = await MediaService.save_file(file_in_memory.getvalue(), "jpg")

    # Відправляємо в Redis ТІЛЬКИ шлях!
    task_id = await TaskService.submit_image_task(
        file_path, message.from_user.id, user_language
    )

    asyncio.create_task(
        watchdog_task(
            bot,
            message.chat.id,
            status_msg.message_id,
            task_id,
            i18n,
            state,
            TASK_TIMEOUT_PHOTO,
        )
    )


@router.message(F.text & ~F.text.startswith("/"), StateFilter(default_state))
async def handle_food_text(
    message: Message, bot: Bot, state: FSMContext, i18n: I18nContext
):
    """Приймає текст і передає його Celery-воркеру для парсингу."""
    if not message.text or not isinstance(message.from_user, User):
        return

    user_language = i18n.locale
    status_msg = await message.reply(i18n.get("status-analyzing-text"))

    task_id = await TaskService.submit_text_task(
        message.text, message.from_user.id, user_language
    )

    asyncio.create_task(
        watchdog_task(
            bot,
            message.chat.id,
            status_msg.message_id,
            task_id,
            i18n,
            state,
            TASK_TIMEOUT_TEXT,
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
    user_language = i18n.locale
    status_msg = await message.reply(i18n.get("status-listening-voice"))

    file_in_memory = io.BytesIO()
    await bot.download(message.voice, destination=file_in_memory)
    # Віддаємо збереження сервісу
    file_path = await MediaService.save_file(file_in_memory.getvalue(), "ogg")

    # Відправляємо в Redis ТІЛЬКИ шлях!
    task_id = await TaskService.submit_voice_task(
        file_path, message.from_user.id, user_language
    )

    asyncio.create_task(
        watchdog_task(
            bot,
            message.chat.id,
            status_msg.message_id,
            task_id,
            i18n,
            state,
            TASK_TIMEOUT_VOICE,
        )
    )


# ==========================================
# ОБРОБКА КНОПОК ТА СТАНІВ (FSM)
# ==========================================


@router.callback_query(F.data.startswith("weight_"), FoodLogState.waiting_for_weight)
async def process_weight_selection(
    callback: CallbackQuery, state: FSMContext, i18n: I18nContext
):
    """Обробляє вибір ваги (кнопки 100г, 200г або 'інша'). Жодної сесії в аргументах."""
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

    try:
        # Обгортаємо виклик бази даних у транзакцію UoW
        async with UnitOfWork() as uow:
            result = await NutritionService.save_custom_weight(
                callback.from_user.id, product_info, weight, uow
            )

        # result тепер чистий DTO, ніяких перевірок статусу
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

    except DomainError as e:
        # Обробка доменних помилок на рівні презентації
        error_msg = i18n.get(f"error-{str(e)}", default=i18n.get("save-error"))
        await callback.message.edit_text(error_msg)

    await state.clear()


@router.message(FoodLogState.waiting_for_weight, F.text)
async def process_custom_weight_text(
    message: Message, state: FSMContext, i18n: I18nContext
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
        await message.answer(i18n.get("data-lost"))
        await state.clear()
        return
    try:
        # Ізольована транзакція
        async with UnitOfWork() as uow:
            result = await NutritionService.save_custom_weight(
                message.from_user.id, product_info, weight, uow
            )

        # Форматування з чистого DTO, жодних if result.get("status") == "error"
        text = i18n.get(
            "save-success-detailed",
            name=result["product_name"],
            weight=result["weight"],
            cal=result["cal"],
            prot=result["prot"],
            fat=result["fat"],
            carb=result["carb"],
        )
        await message.answer(text)

    except DomainError as e:
        # Маршрутизація помилок через i18n
        error_msg = i18n.get(f"error-{str(e)}", default=i18n.get("save-error"))
        await message.answer(error_msg)

    finally:
        await state.clear()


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
    callback: CallbackQuery, state: FSMContext, i18n: I18nContext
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

    try:
        # Ініціалізація транзакції ПРАВИЛЬНО
        async with UnitOfWork() as uow:
            result = await NutritionService.update_item_weight(item_id, new_weight, uow)

        # Жодних перевірок status. Віддаємо чистий DTO.
        await callback.message.edit_text(
            i18n.get("edit-success", name=result["food_name"], weight=new_weight)
        )
    except DomainError as e:
        error_msg = i18n.get(f"error-{str(e)}", default=i18n.get("edit-error"))
        await callback.message.edit_text(error_msg)
    finally:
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
    message: Message, state: FSMContext, i18n: I18nContext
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
        await state.clear()
        await message.reply(i18n.get("edit-not-found"))
        return
    try:
        async with UnitOfWork() as uow:
            result = await NutritionService.update_item_weight(item_id, new_weight, uow)

        text = i18n.get(
            "edit-success",
            name=result["food_name"],
            weight=result["new_weight"],
            cal=result["new_cal"],
        )
        await message.answer(text)

    except DomainError as e:
        error_msg = i18n.get(f"error-{str(e)}", default=i18n.get("save-error"))
        await message.answer(error_msg)

    finally:
        await state.clear()
