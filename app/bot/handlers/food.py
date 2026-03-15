import io

from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import default_state
from aiogram.types import CallbackQuery, Message, User
from aiogram_i18n import I18nContext
from aiogram_i18n.exceptions import KeyNotFoundError

from app.bot.keyboards.inline import get_edit_item_weight_keyboard
from app.bot.states.food import EditWeightState, FoodLogState
from app.core.constants import TASK_TIMEOUT_PHOTO, TASK_TIMEOUT_TEXT, TASK_TIMEOUT_VOICE
from app.core.exceptions import DomainError
from app.core.services.media_service import MediaService
from app.core.services.nutrition_service import NutritionService
from app.core.services.task_service import TaskService
from app.infrastructure.database.session import AsyncSessionLocal
from app.infrastructure.database.uow import UnitOfWork

router = Router()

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

    await TaskService.submit_image_task(
        file_path,
        message.from_user.id,
        user_language,
        message.chat.id,
        status_msg.message_id,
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

    await TaskService.submit_text_task(
        text=message.text,
        user_id=message.from_user.id,
        language=user_language,
        chat_id=message.chat.id,
        message_id=status_msg.message_id,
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

    await TaskService.submit_voice_task(
        file_path,
        message.from_user.id,
        user_language,
        message.chat.id,
        status_msg.message_id,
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
        async with UnitOfWork(AsyncSessionLocal) as uow:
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
        try:
            error_msg = i18n.get(f"error-{str(e)}")
        except KeyNotFoundError:
            # Дефолтний текст помилки, якщо специфічної немає в .ftl
            error_msg = i18n.get("save-error")
        await callback.message.edit_text(error_msg) # або message.answer для текстових хендлерів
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
        async with UnitOfWork(AsyncSessionLocal) as uow:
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

        # Маршрутизація помилок через i18n
    except DomainError as e:
        try:
            error_msg = i18n.get(f"error-{str(e)}")
        except KeyNotFoundError:
            # Дефолтний текст помилки, якщо специфічної немає в .ftl
            error_msg = i18n.get("save-error")
        await message.answer(error_msg) # або message.answer для текстових хендлерів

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
        # Жорстка ін'єкція методу перекладу з локального контексту aiogram_i18n
        reply_markup=get_edit_item_weight_keyboard(_get=i18n.get, locale=user_language),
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
        async with UnitOfWork(AsyncSessionLocal) as uow:
            result = await NutritionService.update_item_weight(item_id, new_weight, uow)

        # Жодних перевірок status. Віддаємо чистий DTO.
        await callback.message.edit_text(
            i18n.get("edit-success", name=result["food_name"], weight=new_weight)
        )
    except DomainError as e:
        try:
            error_msg = i18n.get(f"error-{str(e)}")
        except KeyNotFoundError:
            # Дефолтний текст помилки, якщо специфічної немає в .ftl
            error_msg = i18n.get("save-error")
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
        async with UnitOfWork(AsyncSessionLocal) as uow:
            result = await NutritionService.update_item_weight(item_id, new_weight, uow)

        text = i18n.get(
            "edit-success",
            name=result["food_name"],
            weight=result["new_weight"],
            cal=result["new_cal"],
        )
        await message.answer(text)

    except DomainError as e:
        try:
            error_msg = i18n.get(f"error-{str(e)}")
        except KeyNotFoundError:
            # Дефолтний текст помилки, якщо специфічної немає в .ftl
            error_msg = i18n.get("save-error")
        await message.answer(error_msg) # або message.answer для текстових хендлерів

    finally:
        await state.clear()
