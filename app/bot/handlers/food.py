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
    message: Message, bot: Bot, state: FSMContext, session: AsyncSession
):
    if not message.photo or not message.from_user:
        return

    status_msg = await message.reply("🔍 <b>Аналізую фото...</b>")
    await bot.send_chat_action(chat_id=message.chat.id, action="typing")

    file_in_memory = io.BytesIO()
    await bot.download(message.photo[-1], destination=file_in_memory)

    orchestrator = FoodOrchestrator()
    result = await orchestrator.process_image_log(
        file_in_memory.getvalue(), message.from_user.id, session
    )

    if result.get("status") == "barcode_found":
        product_info = result["product"]
        await state.update_data(product=product_info)

        text = (
            f"🍏 <b>{product_info['name']}</b> ({product_info['brand']})\n\n"
            f"📊 <b>На 100г:</b>\n"
            f"🔥 {product_info['calories_per_100g']} ккал | 🥩 {product_info['protein_per_100g']}г\n\n"
            f"👇 <b>Обери вагу, яку ти з'їв:</b>"
        )
        await state.set_state(FoodLogState.waiting_for_weight)
        await status_msg.edit_text(
            text,
            reply_markup=get_weight_keyboard(product_info.get("default_weight", 100.0)),
        )
        return

    if result.get("status") == "error":
        msg = result.get("message")
        if msg == "user_not_found":
            await status_msg.edit_text(
                "❌ Я не знайшов тебе у базі. Будь ласка, натисни /start."
            )
        elif msg == "barcode_not_found_in_db":
            await status_msg.edit_text(
                f"🔍 <b>Штрих-код:</b> <code>{result.get('barcode', '')}</code>\nНе знайдено в базі."
            )
        else:
            await status_msg.edit_text(
                "❌ На жаль, я не зміг розпізнати їжу на цьому фото."
            )
        return

    await _send_success_meal_response(message, status_msg, result, "по фото")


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
async def handle_food_voice(message: Message, bot: Bot, session: AsyncSession):
    if not message.voice or not message.from_user:
        return

    status_msg = await message.reply("🎧 <b>Слухаю твоє повідомлення...</b>")
    await bot.send_chat_action(chat_id=message.chat.id, action="typing")

    file_in_memory = io.BytesIO()
    await bot.download(message.voice, destination=file_in_memory)

    orchestrator = FoodOrchestrator()
    result = await orchestrator.process_voice_log(
        file_in_memory.getvalue(), message.from_user.id, session
    )

    if result.get("status") == "error":
        await _handle_orchestrator_error(status_msg, result.get("message"))
        return

    await status_msg.edit_text(
        f"🗣 <b>Ти сказав:</b> <i>«{result.get('transcribed_text')}»</i>"
    )
    await _send_success_meal_response(message, None, result, "з голосу")


@router.callback_query(F.data.startswith("weight_"))
async def process_weight_button(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession
):
    if not callback.data or not isinstance(callback.message, Message):
        return

    data = await state.get_data()
    if not data.get("product"):
        await callback.message.edit_reply_markup(reply_markup=None)
        await callback.message.reply(
            "❌ Сесія застаріла. Будь ласка, надішліть фото ще раз."
        )
        await state.clear()
        return

    action = callback.data.replace("weight_", "")
    if action == "custom":
        await callback.message.edit_reply_markup(reply_markup=None)
        await callback.message.reply(
            "✍️ Напиши вагу в грамах (тільки цифру, наприклад: 45):"
        )
        return

    await _process_and_save_weight(
        callback.message, callback.from_user.id, float(action), state, session
    )
    await callback.answer()


@router.message(FoodLogState.waiting_for_weight)
async def process_custom_weight(
    message: Message, state: FSMContext, session: AsyncSession
):
    if not message.text or not message.from_user:
        return
    try:
        weight = float(message.text.replace(",", ".").strip())
        await _process_and_save_weight(
            message, message.from_user.id, weight, state, session
        )
    except ValueError:
        await message.reply("❌ Будь ласка, введи коректне число (наприклад: 50).")


@router.callback_query(F.data.startswith("edit_weight_"))
async def process_edit_weight_btn(callback: CallbackQuery, state: FSMContext):
    if not callback.data or not isinstance(callback.message, Message):
        return

    item_id = int(callback.data.replace("edit_weight_", ""))
    await state.update_data(edit_item_id=item_id)
    await state.set_state(EditWeightState.waiting_for_new_weight)

    await callback.message.reply("✍️ Напиши правильну вагу в грамах (наприклад: 250):")
    await callback.answer()


@router.message(EditWeightState.waiting_for_new_weight)
async def process_new_weight_input(
    message: Message, state: FSMContext, session: AsyncSession
):
    if not message.text:
        return
    try:
        new_weight = float(message.text.replace(",", ".").strip())
    except ValueError:
        return await message.reply(
            "❌ Будь ласка, введи коректне число (наприклад: 250)."
        )

    data = await state.get_data()
    item_id = data.get("edit_item_id")
    if not item_id:
        return await state.clear()

    orchestrator = FoodOrchestrator()
    result = await orchestrator.update_meal_item_weight(item_id, new_weight, session)

    if result.get("status") == "success":
        await message.reply(
            f"✅ Вагу для <b>{result['food_name']}</b> оновлено на {result['new_weight']}г!\n"
            f"Нова калорійність: {result['new_cal']} ккал."
        )
    else:
        await message.reply("❌ Запис не знайдено або виникла помилка.")

    await state.clear()


# ================= ВНУТРІШНІ ХЕЛПЕРИ ДЛЯ ХЕНДЛЕРА =================


async def _send_success_meal_response(
    message: Message, status_msg: Message | None, result: dict, source_text: str = ""
):
    """Формує та відправляє стандартизовану відповідь про успішний лог їжі."""
    if status_msg:
        await status_msg.delete()

    source_tag = f" ({source_text})" if source_text else ""
    response_text = f"✅ <b>Записано у щоденник{source_tag}:</b>\n\n"
    added_items_for_kb = []

    for item in result["items"]:
        added_items_for_kb.append({"id": item["id"], "name": item["name"]})
        response_text += (
            f"🍽 <b>{item['name']}</b> ({item['weight']}г)\n"
            f"   🔥 {item['cal']} ккал | 🥩 {item['prot']}г | 🧈 {item['fat']}г | 🍞 {item['carb']}г\n"
        )

    response_text += f"\n📊 <b>Разом за прийом:</b> {result['total_calories']} ккал"
    await message.reply(
        response_text, reply_markup=get_edit_meal_keyboard(added_items_for_kb)
    )


async def _handle_orchestrator_error(status_msg: Message, error_code: str | None):
    if error_code == "user_not_found":
        await status_msg.edit_text(
            "❌ Я не знайшов тебе у базі. Будь ласка, натисни /start."
        )
    else:
        await status_msg.edit_text("❌ Не вдалося розпізнати їжу. Спробуй ще раз.")


async def _process_and_save_weight(
    message: Message,
    user_id: int,
    weight: float,
    state: FSMContext,
    session: AsyncSession,
):
    data = await state.get_data()
    orchestrator = FoodOrchestrator()
    result = await orchestrator.save_custom_weight_meal(
        user_id, data["product"], weight, session
    )

    if result.get("status") == "success":
        text = (
            f"✅ <b>Записано у щоденник!</b>\n\n"
            f"🍏 <b>{result['product_name']}</b> ({result['weight']}г)\n"
            f"🔥 {result['cal']} ккал\n"
            f"🥩 Білки: {result['prot']}г\n"
            f"🧈 Жири: {result['fat']}г\n"
            f"🍞 Вуглеводи: {result['carb']}г"
        )
        await message.reply(text)
    else:
        await message.reply(
            "❌ Помилка збереження. Можливо, ти не зареєстрований (/start)."
        )

    await state.clear()
