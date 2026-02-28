import io

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.keyboards.inline import get_weight_keyboard
from app.bot.states.food import FoodLogState
from app.core.skills.barcode import detect_barcode
from app.core.skills.nutrition_calc import analyze_food_text
from app.core.skills.ocr import analyze_food_image
from app.core.skills.openfoodfacts import fetch_from_openfoodfacts
from app.infrastructure.database.models import Meal, MealItem, Product, User

router = Router()


@router.message(F.photo)
async def handle_food_photo(message: Message, bot: Bot, state: FSMContext):
    if not message.photo:
        return

    photo = message.photo[-1]

    # Відправляємо перше повідомлення, щоб юзер бачив, що процес пішов
    status_msg = await message.reply("🔍 <b>Аналізую фото...</b>")
    await bot.send_chat_action(chat_id=message.chat.id, action="typing")

    file_in_memory = io.BytesIO()
    await bot.download(photo, destination=file_in_memory)
    image_bytes = file_in_memory.getvalue()

    # LEVEL 1: Спочатку шукаємо штрих-код
    barcode = detect_barcode(image_bytes)

    if barcode:
        await status_msg.edit_text(
            f"🔍 <b>Штрих-код:</b> <code>{barcode}</code>\nШукаю інформацію в базі..."
        )
        product_info = await fetch_from_openfoodfacts(barcode)

        # ДОДАНО: Ін'єктуємо штрих-код у словник для БД
        if product_info:
            product_info["barcode"] = barcode

    else:
        # LEVEL 3: Якщо штрих-коду немає, відправляємо фото в AI Vision
        await status_msg.edit_text(
            "👁 <b>Штрих-код не знайдено. Аналізую страву через ШІ...</b>"
        )
        product_info = await analyze_food_image(image_bytes)

    # Спільна логіка виведення кнопок (працює і для бази, і для ШІ)
    if product_info:
        await state.update_data(product=product_info)
        weight = product_info["default_weight"]

        icon = "🍏" if barcode else "👁"
        text = (
            f"{icon} <b>{product_info['name']}</b> ({product_info['brand']})\n\n"
            f"📊 <b>На 100г:</b>\n"
            f"🔥 {product_info['calories_per_100g']} ккал | 🥩 {product_info['protein_per_100g']}г | 🧈 {product_info['fat_per_100g']}г | 🍞 {product_info['carbs_per_100g']}г\n\n"
            f"👇 <b>Обери вагу, яку ти з'їв:</b>"
        )

        await state.set_state(FoodLogState.waiting_for_weight)
        await status_msg.edit_text(text, reply_markup=get_weight_keyboard(weight))
    else:
        await status_msg.edit_text(
            "❌ На жаль, я не зміг розпізнати їжу на цьому фото."
        )


@router.message(F.text & ~F.text.startswith("/"))
async def handle_food_text(
    message: Message, bot: Bot, state: FSMContext, session: AsyncSession
):
    """
    Обробник для текстових повідомлень (Level 2).
    Аналізує написане через ШІ та одразу зберігає в щоденник.
    """
    if not message.text or not message.from_user:
        return

    # Щоб бот не реагував на введення ручної ваги з кнопок (FSM стан)
    current_state = await state.get_state()
    if current_state == FoodLogState.waiting_for_weight.state:
        return

    status_msg = await message.reply("🧠 <b>Аналізую твій запис...</b>")
    await bot.send_chat_action(chat_id=message.chat.id, action="typing")

    product_info = await analyze_food_text(message.text)

    if product_info:
        # Зберігаємо дані в FSM, як ми це робили зі штрих-кодами
        await state.update_data(product=product_info)
        weight = product_info["default_weight"]

        # Прибираємо проміжне повідомлення
        await status_msg.delete()

        # МАГІЯ: Використовуємо нашу існуючу логіку збереження в БД!
        await save_meal_and_finish(
            message, message.from_user.id, state, session, weight
        )
    else:
        await status_msg.edit_text(
            "❌ Не вдалося розпізнати їжу з тексту. Спробуй написати конкретніше (наприклад: '2 варені яйця і 150г гречки')."
        )


@router.callback_query(F.data.startswith("weight_"))
async def process_weight_button(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession
):
    if not callback.data or not isinstance(callback.message, Message):
        return

    # 1. Перевіряємо наявність даних у стані ОДРАЗУ при натисканні на кнопку
    data = await state.get_data()
    if not data.get("product"):
        await callback.message.edit_reply_markup(
            reply_markup=None
        )  # Прибираємо неактуальні кнопки
        await callback.message.reply(
            "❌ Сесія застаріла або дані втрачено. Будь ласка, надішліть фото ще раз."
        )
        await callback.answer()
        await state.clear()
        return

    action = callback.data.replace("weight_", "")

    if action == "custom":
        await callback.message.edit_reply_markup(reply_markup=None)
        await callback.message.reply(
            "✍️ Напиши вагу в грамах (тільки цифру, наприклад: 45):"
        )
        await callback.answer()
        return

    weight_grams = float(action)
    await save_meal_and_finish(
        callback.message, callback.from_user.id, state, session, weight_grams
    )
    await callback.answer()


@router.message(FoodLogState.waiting_for_weight)
async def process_custom_weight(
    message: Message, state: FSMContext, session: AsyncSession
):
    if not message.text or not message.from_user:
        return

    try:
        weight_grams = float(message.text.replace(",", ".").strip())
        # Передаємо ID реального користувача
        await save_meal_and_finish(
            message, message.from_user.id, state, session, weight_grams
        )
    except ValueError:
        await message.reply("❌ Будь ласка, введи коректне число (наприклад: 50).")


# Оновлена сигнатура: тепер приймає user_id: int
async def save_meal_and_finish(
    message: Message,
    user_id: int,
    state: FSMContext,
    session: AsyncSession,
    weight: float,
):
    data = await state.get_data()
    product = data.get("product")

    # Безпечна обробка відсутності продукту в FSM (наприклад, якщо сервер перезавантажився)
    if not product:
        await message.reply(
            "❌ Сесія застаріла або дані втрачено. Будь ласка, надішліть фото ще раз."
        )
        await state.clear()
        return

    multiplier = weight / 100.0
    cal_portion = round(product["calories_per_100g"] * multiplier, 1)
    prot_portion = round(product["protein_per_100g"] * multiplier, 1)
    fat_portion = round(product["fat_per_100g"] * multiplier, 1)
    carb_portion = round(product["carbs_per_100g"] * multiplier, 1)

    # Шукаємо користувача за переданим user_id
    user_stmt = select(User).where(User.telegram_id == user_id)
    db_user = (await session.execute(user_stmt)).scalar_one_or_none()

    # М'яка обробка, якщо юзера немає в базі
    if not db_user:
        await message.reply(
            "❌ Я не знайшов тебе у базі. Будь ласка, натисни /start для реєстрації."
        )
        await state.clear()
        return

    barcode = product["barcode"]
    prod_stmt = select(Product).where(Product.barcode == barcode)
    db_product = (await session.execute(prod_stmt)).scalar_one_or_none()

    if not db_product:
        db_product = Product(
            name=product["name"],
            brand=product["brand"],
            barcode=barcode,
            calories_per_100g=product["calories_per_100g"],
            protein_per_100g=product["protein_per_100g"],
            fat_per_100g=product["fat_per_100g"],
            carbs_per_100g=product["carbs_per_100g"],
            source=product["source"],
        )
        session.add(db_product)
        await session.flush()

    new_meal = Meal(
        user_id=db_user.id,
        total_calories=cal_portion,
        total_protein=prot_portion,
        total_fat=fat_portion,
        total_carbs=carb_portion,
    )
    session.add(new_meal)
    await session.flush()

    meal_item = MealItem(
        meal_id=new_meal.id,
        product_id=db_product.id,
        food_name=db_product.name,
        grams=weight,
        calculated_calories=cal_portion,
        calculated_protein=prot_portion,
        calculated_fat=fat_portion,
        calculated_carbs=carb_portion,
    )
    session.add(meal_item)

    await session.commit()

    text = (
        f"✅ <b>Записано у щоденник!</b>\n\n"
        f"🍏 <b>{product['name']}</b> ({weight}г)\n"
        f"🔥 {cal_portion} ккал\n"
        f"🥩 Білки: {prot_portion}г\n"
        f"🧈 Жири: {fat_portion}г\n"
        f"🍞 Вуглеводи: {carb_portion}г"
    )

    await message.reply(text)
    await state.clear()
