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
from app.bot.states.food import CorrectProductState, EditWeightState, FoodLogState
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
    if not message.photo or not isinstance(message.from_user, User):
        return

    await state.clear()
    user_language = i18n.locale
    status_msg = await message.reply(i18n.get("status-analyzing-photo"))

    file_in_memory = io.BytesIO()
    await bot.download(message.photo[-1], destination=file_in_memory)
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
    if not message.text or not isinstance(message.from_user, User):
        return

    user_language = i18n.locale
    status_msg = await message.reply(i18n.get("status-analyzing-text"))

    await task_queue.submit_text_task(
        text=message.text,
        user_id=user.id,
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
    file_path = await MediaService.save_file(file_in_memory.getvalue(), "ogg")

    await task_queue.submit_voice_task(
        file_path=file_path,
        user_id=user.id,
        language=user_language,
        chat_id=message.chat.id,
        message_id=status_msg.message_id,
    )


# ==========================================
# ОБРОБКА КНОПОК ТА СТАНІВ (FSM) — ВАГА
# ==========================================


@router.callback_query(F.data.startswith("weight_"), FoodLogState.waiting_for_weight)
async def process_weight_selection(
    callback: CallbackQuery,
    state: FSMContext,
    i18n: I18nContext,
    user: UserDTO,
    meal_service: MealService,
):
    if not callback.data or not isinstance(callback.message, Message):
        return

    data = await state.get_data()
    product_info = data.get("product")

    if not product_info:
        await callback.answer(i18n.get("data-lost"), show_alert=True)
        await callback.message.delete()
        await state.clear()
        return

    action = callback.data.split("_")[1]
    if action == "custom":
        from app.bot.keyboards.inline import get_weight_back_keyboard

        # Зберігаємо стару картку і клавіатуру, щоб мати куди повернутись
        await state.update_data(
            old_text=callback.message.html_text,
            old_markup=callback.message.reply_markup.model_dump_json()
            if callback.message.reply_markup
            else None,
            target_msg_id=callback.message.message_id,
        )

        await state.set_state(FoodLogState.waiting_for_weight)
        await callback.answer()
        await callback.message.edit_text(
            i18n.get("weight-prompt"),
            reply_markup=get_weight_back_keyboard(i18n.get, i18n.locale),
        )
        return

    try:
        weight = float(action)
    except ValueError:
        return

    try:
        product_dto = FoodItemDTO.model_validate(product_info)
        result = await meal_service.save_custom_weight(user.id, product_dto, weight)
        text, keyboard = UIBuilder.build_success_meal_response(
            result, i18n.get, i18n.locale
        )
        await callback.message.edit_text(text, reply_markup=keyboard)

    except DomainError as e:
        try:
            error_msg = i18n.get(f"error-{str(e)}")
        except KeyNotFoundError:
            error_msg = i18n.get("save-error")
        await callback.message.edit_text(error_msg)
    await state.clear()


@router.callback_query(
    F.data == "cancel_barcode_weight", StateFilter(FoodLogState.waiting_for_weight)
)
async def process_weight_back(
    callback: CallbackQuery, state: FSMContext, i18n: I18nContext
):
    """Повертає стару клавіатуру вибору ваги для розпізнаного штрих-коду."""
    # ДОДАНО: Рання перевірка типу (Guard clause)
    if not isinstance(callback.message, Message):
        return
    data = await state.get_data()
    old_text = data.get("old_text")
    old_markup_json = data.get("old_markup")

    if old_text and old_markup_json and isinstance(callback.message, Message):
        from aiogram.types import InlineKeyboardMarkup

        markup = InlineKeyboardMarkup.model_validate_json(old_markup_json)
        await callback.message.edit_text(text=old_text, reply_markup=markup)
    else:
        await callback.message.edit_text(i18n.get("data-lost"))
        await state.clear()

    await callback.answer()


@router.message(StateFilter(FoodLogState.waiting_for_weight))
async def process_custom_weight_input(
    message: Message,
    state: FSMContext,
    i18n: I18nContext,
    bot: Bot,
    user: UserDTO,
    meal_service: MealService,
):
    """Обробляє ручне введення ваги для щойно розпізнаного продукту (in-place оновлення)."""
    data = await state.get_data()
    target_msg_id = data.get("target_msg_id")

    # Гарантовано видаляємо повідомлення юзера (в т.ч. фото чи сміття)
    try:
        await message.delete()
    except Exception:
        pass

    weight = None
    if message.text:
        try:
            val = float(message.text.replace(",", ".").strip())
            if val > 0:
                weight = val
        except ValueError:
            pass

    if weight is None:
        from app.bot.keyboards.inline import get_weight_back_keyboard

        error_text = f"❌ {i18n.get('weight-invalid')}\n\n{i18n.get('weight-prompt')}"

        if target_msg_id:
            try:
                await bot.edit_message_text(
                    text=error_text,
                    chat_id=message.chat.id,
                    message_id=target_msg_id,
                    reply_markup=get_weight_back_keyboard(i18n.get, i18n.locale),
                )
            except Exception:
                pass
        else:
            await message.answer(
                error_text, reply_markup=get_weight_back_keyboard(i18n.get, i18n.locale)
            )
        return

    product_info = data.get("product")
    if not isinstance(product_info, dict):
        await message.answer(i18n.get("data-lost"))
        await state.clear()
        return

    try:
        product_dto = FoodItemDTO.model_validate(product_info)
        result = await meal_service.save_custom_weight(user.id, product_dto, weight)

        text, keyboard = UIBuilder.build_success_meal_response(
            result, i18n.get, i18n.locale
        )

        if target_msg_id:
            await bot.edit_message_text(
                text=text,
                chat_id=message.chat.id,
                message_id=target_msg_id,
                reply_markup=keyboard,
            )
        else:
            await message.answer(text, reply_markup=keyboard)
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


@router.callback_query(F.data.startswith("edit_weight_"))
async def process_edit_meal_button(
    callback: CallbackQuery, state: FSMContext, i18n: I18nContext
):
    if not callback.data or not isinstance(callback.message, Message):
        return

    item_id = int(callback.data.split("_")[-1])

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
    if not callback.data or not isinstance(callback.message, Message):
        return

    data = await state.get_data()
    item_id = data.get("edit_item_id")

    if not isinstance(item_id, int):
        await callback.answer(i18n.get("edit-not-found"), show_alert=True)
        await state.clear()
        return

    action = callback.data.split("_")[-1]

    if action == "custom":
        from app.bot.keyboards.inline import get_edit_weight_back_keyboard

        await state.update_data(old_text=callback.message.html_text)
        await callback.answer()
        await callback.message.edit_text(
            i18n.get("edit-weight-prompt"),
            reply_markup=get_edit_weight_back_keyboard(i18n.get, i18n.locale),
        )
        return

    try:
        if action == "delete":
            updated_meal = await meal_service.delete_item(user.id, item_id)
            if not updated_meal:
                await callback.message.edit_text(i18n.get("meal-deleted-completely"))
                await callback.answer(i18n.get("item-deleted"))
                await state.clear()
                return
            await callback.answer(i18n.get("item-deleted"))
        else:
            weight = float(action)
            updated_meal = await meal_service.update_item_weight(
                user.id, item_id, weight
            )
            await callback.answer()

        text, keyboard = UIBuilder.build_updated_meal_response(
            updated_meal, i18n.get, i18n.locale
        )
        await callback.message.edit_text(text, reply_markup=keyboard)

    except DomainError as e:
        try:
            error_msg = i18n.get(f"error-{str(e)}")
        except KeyNotFoundError:
            error_msg = i18n.get("save-error")
        await callback.message.edit_text(error_msg)
    finally:
        if action != "custom":
            await state.clear()


@router.callback_query(
    F.data == "ew_cancel", StateFilter(EditWeightState.waiting_for_new_weight)
)
async def process_edit_weight_cancel(
    callback: CallbackQuery, state: FSMContext, i18n: I18nContext
):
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
            await callback.message.edit_text(text=old_text, reply_markup=markup)
        else:
            await callback.message.edit_reply_markup(reply_markup=markup)

    await callback.answer(i18n.get("cancel-success"))


@router.message(StateFilter(EditWeightState.waiting_for_new_weight))
async def process_edit_meal_weight_text(
    message: Message,
    state: FSMContext,
    i18n: I18nContext,
    bot: Bot,
    user: UserDTO,
    meal_service: MealService,
):
    data = await state.get_data()
    target_msg_id = data.get("target_msg_id")

    try:
        await message.delete()
    except Exception:
        pass

    new_weight = None
    if message.text:
        try:
            val = float(message.text.replace(",", ".").strip())
            if val > 0:
                new_weight = val
        except ValueError:
            pass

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
        return

    item_id = data.get("edit_item_id")

    if not isinstance(item_id, int):
        await state.clear()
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


# ==========================================
# ВИПРАВЛЕННЯ НАЗВИ ПРОДУКТУ (CorrectProductState)
# ==========================================


@router.callback_query(F.data.startswith("correct_product_"))
async def process_correct_product_button(
    callback: CallbackQuery,
    state: FSMContext,
    i18n: I18nContext,
):
    if not callback.data or not isinstance(callback.message, Message):
        return

    item_id = int(callback.data.split("_")[-1])

    await state.update_data(
        correct_item_id=item_id,
        target_msg_id=callback.message.message_id,
    )
    await state.set_state(CorrectProductState.waiting_for_product_name)

    from aiogram.utils.keyboard import InlineKeyboardBuilder

    builder = InlineKeyboardBuilder()
    builder.button(
        text=i18n.get("kb-cancel", locale=i18n.locale),
        callback_data="cancel_correct_product",
    )

    prompt_msg = await callback.message.answer(
        i18n.get("correct-product-prompt"),
        reply_markup=builder.as_markup(),
    )
    await state.update_data(prompt_msg_id=prompt_msg.message_id)
    await callback.answer()


@router.callback_query(
    F.data == "cancel_correct_product",
    StateFilter(CorrectProductState.waiting_for_product_name),
)
async def process_correct_product_cancel(
    callback: CallbackQuery,
    state: FSMContext,
    i18n: I18nContext,
):
    if not isinstance(callback.message, Message):
        await state.clear()
        await callback.answer()
        return

    await state.clear()
    try:
        await callback.message.delete()
    except Exception:
        pass

    await callback.answer(i18n.get("cancel-success"))


@router.message(StateFilter(CorrectProductState.waiting_for_product_name))
async def process_correct_product_name(
    message: Message,
    bot: Bot,
    state: FSMContext,
    i18n: I18nContext,
    user: UserDTO,
    task_queue: ITaskQueue,
):
    data = await state.get_data()
    item_id = data.get("correct_item_id")
    target_msg_id = data.get("target_msg_id")
    prompt_msg_id = data.get("prompt_msg_id")

    if not isinstance(item_id, int):
        await message.reply(i18n.get("edit-not-found"))
        await state.clear()
        return

    # Не текст — залишаємось у стані, просимо ще раз
    if not message.text or not message.text.strip():
        await message.reply(i18n.get("correct-product-text-only"))
        return

    await state.clear()

    try:
        await message.delete()
    except Exception:
        pass

    if prompt_msg_id:
        try:
            await bot.delete_message(chat_id=message.chat.id, message_id=prompt_msg_id)
        except Exception:
            pass

    # Визначаємо message_id для воркера.
    # Спробуємо замінити картку на статус in-place.
    # Якщо не вдається — надсилаємо нове повідомлення.
    # У будь-якому разі effective_message_id гарантовано int.
    if target_msg_id is not None:
        try:
            await bot.edit_message_text(
                text=i18n.get("status-analyzing-text"),
                chat_id=message.chat.id,
                message_id=target_msg_id,
                reply_markup=None,
            )
            effective_message_id: int = target_msg_id
        except Exception:
            status_msg = await bot.send_message(
                message.chat.id, i18n.get("status-analyzing-text")
            )
            effective_message_id = status_msg.message_id
    else:
        status_msg = await bot.send_message(
            message.chat.id, i18n.get("status-analyzing-text")
        )
        effective_message_id = status_msg.message_id

    await task_queue.submit_replace_item_task(
        item_id=item_id,
        new_product_text=message.text.strip(),
        user_id=user.id,
        language=i18n.locale,
        chat_id=message.chat.id,
        message_id=effective_message_id,
    )
