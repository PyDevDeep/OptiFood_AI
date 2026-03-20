import io

from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import default_state
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message, User
from aiogram_i18n import I18nContext
from aiogram_i18n.exceptions import KeyNotFoundError

from app.bot.keyboards.inline import (
    get_edit_item_weight_keyboard,
    get_edit_meal_keyboard,
)
from app.bot.states.food import EditWeightState, FoodLogState
from app.core.exceptions import DomainError
from app.core.ports.task_queue import ITaskQueue
from app.core.services.media_service import MediaService
from app.core.services.nutrition_service import MealService
from app.schemas.food import FoodItemDTO
from app.schemas.user import UserDTO
from app.utils.formatter import UIBuilder

router = Router()

# ==========================================
# ОБРОБКА ВХІДНИХ ДАНИХ (PHOTO, TEXT, VOICE)
# ==========================================


@router.message(F.photo, StateFilter(default_state))
async def handle_food_photo(
    message: Message,
    bot: Bot,
    state: FSMContext,
    i18n: I18nContext,
    user: UserDTO,
    task_queue: ITaskQueue,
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

    await task_queue.submit_image_task(
        file_path=file_path,
        user_id=user.id,
        language=user_language,
        chat_id=message.chat.id,
        message_id=status_msg.message_id,
    )


@router.message(F.text & ~F.text.startswith("/"), StateFilter(default_state))
async def handle_food_text(
    message: Message,
    bot: Bot,
    state: FSMContext,
    i18n: I18nContext,
    user: UserDTO,
    task_queue: ITaskQueue,
):
    """Приймає текст і передає його Celery-воркеру для парсингу."""
    if not message.text or not isinstance(message.from_user, User):
        return

    user_language = i18n.locale
    status_msg = await message.reply(i18n.get("status-analyzing-text"))

    await task_queue.submit_text_task(
        text=message.text,
        user_id=user.id,  # <-- ТЕПЕР ЦЕ ВНУТРІШНІЙ ID З БД
        language=user_language,
        chat_id=message.chat.id,
        message_id=status_msg.message_id,
    )


@router.message(F.voice, StateFilter(default_state))
async def handle_food_voice(
    message: Message,
    bot: Bot,
    state: FSMContext,
    i18n: I18nContext,
    user: UserDTO,
    task_queue: ITaskQueue,
):
    """Приймає голос, завантажує і передає на транскрибацію Celery-воркеру."""
    if not message.voice or not isinstance(message.from_user, User):
        return

    if message.voice.duration > 120 or (
        message.voice.file_size and message.voice.file_size > 5 * 1024 * 1024
    ):
        await message.reply(i18n.get("error-voice-too-long"))
        return

    await state.clear()
    user_language = i18n.locale
    status_msg = await message.reply(i18n.get("status-listening-voice"))

    file_in_memory = io.BytesIO()
    await bot.download(message.voice, destination=file_in_memory)
    # Віддаємо збереження сервісу
    file_path = await MediaService.save_file(file_in_memory.getvalue(), "ogg")

    await task_queue.submit_voice_task(
        file_path=file_path,
        user_id=user.id,  # <-- ТЕПЕР ЦЕ ВНУТРІШНІЙ ID З БД
        language=user_language,
        chat_id=message.chat.id,
        message_id=status_msg.message_id,
    )


# ==========================================
# ОБРОБКА КНОПОК ТА СТАНІВ (FSM)
# ==========================================


@router.callback_query(F.data.startswith("weight_"), FoodLogState.waiting_for_weight)
async def process_weight_selection(
    callback: CallbackQuery,
    state: FSMContext,
    i18n: I18nContext,
    user: UserDTO,  # Отримуємо з middleware
    meal_service: MealService,  #  з middleware
):
    """Обробляє вибір ваги (кнопки 100г, 200г або 'інша'). Жодної сесії в аргументах."""
    if not callback.data or not isinstance(callback.message, Message):
        return

    # Спочатку дістаємо дані. Якщо їх немає — вбиваємо процес одразу.
    data = await state.get_data()
    product_info = data.get("product")

    if not product_info:
        await callback.answer(i18n.get("data-lost"), show_alert=True)
        await callback.message.delete()
        await state.clear()
        return

    action = callback.data.split("_")[1]
    if action == "custom":
        from app.bot.keyboards.inline import get_cancel_keyboard

        await state.set_state(FoodLogState.waiting_for_weight)
        await callback.answer()
        await callback.message.edit_text(
            i18n.get("weight-prompt"),
            reply_markup=get_cancel_keyboard(i18n.get, i18n.locale),
        )
        return

    try:
        weight = float(action)
    except ValueError:
        return

    try:
        # ТРАНСФОРМАЦІЯ DICT -> DTO
        product_dto = FoodItemDTO.model_validate(product_info)

        # Виклик сервісу з правильним контрактом
        result = await meal_service.save_custom_weight(user.id, product_dto, weight)

        # UIBuilder працює вже з готовим словником поза транзакцією
        text, keyboard = UIBuilder.build_success_meal_response(
            result, i18n.get, i18n.locale
        )
        await callback.message.edit_text(text, reply_markup=keyboard)

    except DomainError as e:
        try:
            error_msg = i18n.get(f"error-{str(e)}")
        except KeyNotFoundError:
            # Дефолтний текст помилки, якщо специфічної немає в .ftl
            error_msg = i18n.get("save-error")
        await callback.message.edit_text(
            error_msg
        )  # або message.answer для текстових хендлерів
    await state.clear()


@router.message(StateFilter(FoodLogState.waiting_for_weight))
async def process_custom_weight_input(
    message: Message,
    state: FSMContext,
    i18n: I18nContext,
    user: UserDTO,
    meal_service: MealService,
):
    """Жорстко фільтрує все, крім валідних цифр."""
    from app.bot.keyboards.inline import get_cancel_keyboard

    weight = None
    if message.text:
        try:
            weight = float(message.text.replace(",", ".").strip())
        except ValueError:
            pass

    if weight is None or weight <= 0:
        await message.reply(
            f"{i18n.get('weight-invalid')}\n\n{i18n.get('weight-prompt')}",
            reply_markup=get_cancel_keyboard(i18n.get, i18n.locale),
        )
        return

    data = await state.get_data()
    product_info = data.get("product")

    if not isinstance(product_info, dict):
        await message.answer(i18n.get("data-lost"))
        await state.clear()
        return
    try:
        # ТРАНСФОРМАЦІЯ DICT -> DTO
        product_dto = FoodItemDTO.model_validate(product_info)

        # Передаємо DTO
        result = await meal_service.save_custom_weight(user.id, product_dto, weight)
        # UIBuilder працює вже з готовим словником поза транзакцією
        text, keyboard = UIBuilder.build_success_meal_response(
            result, i18n.get, i18n.locale
        )
        await message.answer(text, reply_markup=keyboard)
    except DomainError as e:
        try:
            error_msg = i18n.get(f"error-{str(e)}")
        except KeyNotFoundError:
            # Дефолтний текст помилки, якщо специфічної немає в .ftl
            error_msg = i18n.get("save-error")
        await message.answer(error_msg)  # або message.answer для текстових хендлерів

    finally:
        await state.clear()


@router.callback_query(F.data == "cancel_action")
async def process_cancel_action(
    callback: CallbackQuery, state: FSMContext, i18n: I18nContext
):
    await state.clear()
    if isinstance(callback.message, Message):
        await callback.message.edit_text(i18n.get("cancel-success"))
    await callback.answer()


@router.callback_query(F.data.startswith("edit_weight_"))
async def process_edit_meal_button(
    callback: CallbackQuery, state: FSMContext, i18n: I18nContext
):
    """Змінює клавіатуру поточного повідомлення на вибір ваги."""
    if not callback.data or not isinstance(callback.message, Message):
        return

    item_id = int(callback.data.split("_")[-1])

    # Зберігаємо ID оригінального повідомлення та стару клавіатуру для скасування
    old_markup = (
        callback.message.reply_markup.model_dump_json()
        if callback.message.reply_markup
        else None
    )

    await state.update_data(
        edit_item_id=item_id,
        target_msg_id=callback.message.message_id,
        old_markup=old_markup,
    )
    await state.set_state(EditWeightState.waiting_for_new_weight)

    # Оновлюємо ТІЛЬКИ клавіатуру, текст картки залишається на місці
    await callback.message.edit_reply_markup(
        reply_markup=get_edit_item_weight_keyboard(_get=i18n.get, locale=i18n.locale)
    )
    await callback.answer()


@router.callback_query(
    F.data.startswith("ew_val_"), StateFilter(EditWeightState.waiting_for_new_weight)
)
async def process_edit_weight_selection(
    callback: CallbackQuery,
    state: FSMContext,
    i18n: I18nContext,
    user: UserDTO,
    meal_service: MealService,
):
    """Обробляє швидкі кнопки ваги під час редагування існуючої страви."""
    if not callback.data or not isinstance(callback.message, Message):
        return

    # 1. Отримуємо ID страви. Ніякого "product_info" тут немає і не може бути!
    data = await state.get_data()
    item_id = data.get("edit_item_id")

    if not isinstance(item_id, int):
        await callback.answer(i18n.get("edit-not-found"), show_alert=True)
        await state.clear()
        return

    # 2. Правильний парсинг екшену (беремо останній елемент, а не 1-й)
    action = callback.data.split("_")[-1]

    # 3. Ручне введення
    if action == "custom":
        from app.bot.keyboards.inline import get_edit_weight_back_keyboard

        # Зберігаємо оригінальний HTML-текст картки, щоб мати куди повернутись
        await state.update_data(old_text=callback.message.html_text)

        await callback.answer()
        await callback.message.edit_text(
            i18n.get("weight-prompt"),
            reply_markup=get_edit_weight_back_keyboard(i18n.get, i18n.locale),
        )
        return

    # 4. Натиснуто конкретну вагу
    try:
        weight = float(action)
    except ValueError:
        return

    try:
        # 5. Викликаємо сервіс оновлення (передаємо weight)
        updated_meal = await meal_service.update_item_weight(user.id, item_id, weight)
        lines = [i18n.get("meal-updated"), ""]
        for item in updated_meal.items:
            lines.append(
                i18n.get(
                    "meal-item-row",
                    name=item.name,
                    weight=item.weight,
                    cal=item.cal,
                    prot=item.prot,
                    fat=item.fat,
                    carb=item.carb,
                )
            )

        lines.append("")
        lines.append(
            i18n.get(
                "total-per-meal",
                cals=updated_meal.total_calories,
                prot=updated_meal.total_protein,
                fat=updated_meal.total_fat,
                carb=updated_meal.total_carbs,
            )
        )

        keyboard = get_edit_meal_keyboard(
            [item.model_dump() for item in updated_meal.items],
            _get=i18n.get,
            locale=i18n.locale,
        )

        await callback.message.edit_text("\n".join(lines), reply_markup=keyboard)

    except DomainError as e:
        try:
            error_msg = i18n.get(f"error-{str(e)}")
        except KeyNotFoundError:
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
    """Повертає стару клавіатуру та текст, діючи як кнопка 'Назад'."""
    data = await state.get_data()
    old_markup_json = data.get("old_markup")
    old_text = data.get("old_text")

    await state.clear()

    markup = (
        InlineKeyboardMarkup.model_validate_json(old_markup_json)
        if old_markup_json
        else None
    )

    if isinstance(callback.message, Message):
        if old_text:
            # Якщо ми були в ручному вводі, відновлюємо і текст, і клавіатуру
            await callback.message.edit_text(text=old_text, reply_markup=markup)
        else:
            # Якщо ми просто натиснули Редагувати і одразу Скасувати
            await callback.message.edit_reply_markup(reply_markup=markup)

    await callback.answer(i18n.get("cancel-success"))


# ЗМІНЕНО: Видалено F.text, тепер ловимо StateFilter(EditWeightState.waiting_for_new_weight)
@router.message(StateFilter(EditWeightState.waiting_for_new_weight))
async def process_edit_meal_weight_text(
    message: Message,
    state: FSMContext,
    i18n: I18nContext,
    bot: Bot,
    user: UserDTO,
    meal_service: MealService,
):
    """Обробляє ручне введення ваги, ловить ВСІ типи повідомлень (в т.ч. фото), видаляє їх і оновлює картку."""
    data = await state.get_data()
    target_msg_id = data.get("target_msg_id")

    # 1. ГАРАНТОВАНО видаляємо повідомлення юзера (фото, стікер, текст тощо)
    try:
        await message.delete()
    except Exception:
        pass

    # 2. ВАЛІДАЦІЯ
    new_weight = None
    if message.text:
        try:
            val = float(message.text.replace(",", ".").strip())
            if val > 0:
                new_weight = val
        except ValueError:
            pass

    # Якщо це було фото, стікер або неправильний текст (new_weight залишився None)
    if new_weight is None:
        from app.bot.keyboards.inline import get_edit_weight_back_keyboard

        error_text = (
            f"❌ {i18n.get('weight-invalid')}\n\n{i18n.get('edit-weight-prompt')}"
        )

        if target_msg_id:
            try:
                await bot.edit_message_text(
                    text=error_text,
                    chat_id=message.chat.id,
                    message_id=target_msg_id,
                    reply_markup=get_edit_weight_back_keyboard(i18n.get, i18n.locale),
                )
            except Exception:
                pass
        else:
            await message.answer(
                error_text,
                reply_markup=get_edit_weight_back_keyboard(i18n.get, i18n.locale),
            )

        # Виходимо, залишаючись у стані редагування
        return

    # 3. БІЗНЕС-ЛОГІКА ТА ФОРМУВАННЯ КАРТКИ
    item_id = data.get("edit_item_id")

    if not isinstance(item_id, int):
        await state.clear()
        # Замінено reply на answer, бо повідомлення юзера вже видалене
        await message.answer(i18n.get("edit-not-found"))
        return

    try:
        updated_meal = await meal_service.update_item_weight(
            user.id, item_id, new_weight
        )

        lines = [i18n.get("meal-updated"), ""]
        for item in updated_meal.items:
            lines.append(
                i18n.get(
                    "meal-item-row",
                    name=item.name,
                    weight=item.weight,
                    cal=item.cal,
                    prot=item.prot,
                    fat=item.fat,
                    carb=item.carb,
                )
            )

        lines.append("")
        lines.append(
            i18n.get(
                "total-per-meal",
                cals=updated_meal.total_calories,
                prot=updated_meal.total_protein,
                fat=updated_meal.total_fat,
                carb=updated_meal.total_carbs,
            )
        )

        from app.bot.keyboards.inline import get_edit_meal_keyboard

        keyboard = get_edit_meal_keyboard(
            [item.model_dump() for item in updated_meal.items],
            _get=i18n.get,
            locale=i18n.locale,
        )

        # Оновлюємо картку
        if target_msg_id:
            await bot.edit_message_text(
                text="\n".join(lines),
                chat_id=message.chat.id,
                message_id=target_msg_id,
                reply_markup=keyboard,
            )
        else:
            await message.answer("\n".join(lines), reply_markup=keyboard)

    except DomainError as e:
        try:
            error_msg = i18n.get(f"error-{str(e)}")
        except KeyNotFoundError:
            error_msg = i18n.get("save-error")

        if target_msg_id:
            await bot.edit_message_text(
                text=error_msg, chat_id=message.chat.id, message_id=target_msg_id
            )
        else:
            await message.answer(error_msg)
    finally:
        await state.clear()
