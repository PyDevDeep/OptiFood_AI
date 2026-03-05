import io

from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import default_state
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.keyboards.inline import get_edit_meal_keyboard, get_weight_keyboard
from app.bot.states.food import EditWeightState, FoodLogState
from app.core.skills.barcode import detect_barcode
from app.core.skills.nutrition_calc import analyze_food_text
from app.core.skills.ocr import analyze_food_image
from app.core.skills.openfoodfacts import fetch_from_openfoodfacts
from app.core.skills.voice import transcribe_voice
from app.infrastructure.database.models import Meal, MealItem, Product, User

router = Router()


@router.message(F.photo, StateFilter(default_state))
async def handle_food_photo(
    message: Message, bot: Bot, state: FSMContext, session: AsyncSession
):
    if not message.photo or not message.from_user:
        return

    photo = message.photo[-1]
    status_msg = await message.reply("🔍 <b>Аналізую фото...</b>")
    await bot.send_chat_action(chat_id=message.chat.id, action="typing")

    file_in_memory = io.BytesIO()
    await bot.download(photo, destination=file_in_memory)
    image_bytes = file_in_memory.getvalue()

    # LEVEL 1: Спочатку шукаємо штрих-код
    barcode = detect_barcode(image_bytes)

    if barcode:
        # Логіка штрих-коду залишається незмінною (чекаємо вибору ваги)
        await status_msg.edit_text(
            f"🔍 <b>Штрих-код:</b> <code>{barcode}</code>\nШукаю інформацію в базі..."
        )
        product_info = await fetch_from_openfoodfacts(barcode)

        if product_info:
            await state.update_data(product=product_info)
            weight = product_info.get("default_weight", 100.0)

            text = (
                f"🍏 <b>{product_info['name']}</b> ({product_info['brand']})\n\n"
                f"📊 <b>На 100г:</b>\n"
                f"🔥 {product_info['calories_per_100g']} ккал | 🥩 {product_info['protein_per_100g']}г | 🧈 {product_info['fat_per_100g']}г | 🍞 {product_info['carbs_per_100g']}г\n\n"
                f"👇 <b>Обери вагу, яку ти з'їв:</b>"
            )
            await state.set_state(FoodLogState.waiting_for_weight)
            await status_msg.edit_text(text, reply_markup=get_weight_keyboard(weight))
        else:
            await status_msg.edit_text(
                f"🔍 <b>Штрих-код:</b> <code>{barcode}</code>\nНе знайдено в базі."
            )

    else:
        # LEVEL 3: Фото без штрих-коду (AI Vision)
        await status_msg.edit_text(
            "👁 <b>Штрих-код не знайдено. Розпізнаю страву...</b>"
        )
        items = await analyze_food_image(image_bytes)

        if items:
            await status_msg.delete()

            user_stmt = select(User).where(User.telegram_id == message.from_user.id)
            db_user = (await session.execute(user_stmt)).scalar_one_or_none()
            if not db_user:
                await message.reply(
                    "❌ Я не знайшов тебе у базі. Будь ласка, натисни /start."
                )
                return

            new_meal = Meal(
                user_id=db_user.id,
                total_calories=0.0,
                total_protein=0.0,
                total_fat=0.0,
                total_carbs=0.0,
            )
            session.add(new_meal)
            await session.flush()

            response_text = "✅ <b>Записано у щоденник (по фото):</b>\n\n"
            added_items = []

            for item in items:
                if not isinstance(item, dict):
                    continue

                amount = float(item.get("amount", 1.0))
                grams_per_unit = float(item.get("grams_per_unit", 100.0))
                weight = round(amount * grams_per_unit, 1)
                multiplier = weight / 100.0

                cal = round(item.get("calories_per_100g", 0) * multiplier, 1)
                prot = round(item.get("protein_per_100g", 0) * multiplier, 1)
                fat = round(item.get("fat_per_100g", 0) * multiplier, 1)
                carb = round(item.get("carbs_per_100g", 0) * multiplier, 1)

                new_meal.total_calories += cal
                new_meal.total_protein += prot
                new_meal.total_fat += fat
                new_meal.total_carbs += carb

                prod_stmt = select(Product).where(
                    Product.barcode == item.get("barcode", "")
                )
                db_product = (await session.execute(prod_stmt)).scalar_one_or_none()

                if not db_product:
                    db_product = Product(
                        name=item.get("name", "Невідомо"),
                        brand=item.get("brand", "AI Vision"),
                        barcode=item.get("barcode", ""),
                        calories_per_100g=item.get("calories_per_100g", 0),
                        protein_per_100g=item.get("protein_per_100g", 0),
                        fat_per_100g=item.get("fat_per_100g", 0),
                        carbs_per_100g=item.get("carbs_per_100g", 0),
                        source=item.get("source", "ai_vision"),
                    )
                    session.add(db_product)
                    await session.flush()

                meal_item = MealItem(
                    meal_id=new_meal.id,
                    product_id=db_product.id,
                    food_name=db_product.name,
                    grams=weight,
                    calculated_calories=cal,
                    calculated_protein=prot,
                    calculated_fat=fat,
                    calculated_carbs=carb,
                )
                session.add(meal_item)
                await session.flush()

                added_items.append({"id": meal_item.id, "name": meal_item.food_name})

                response_text += (
                    f"👁 <b>{item.get('name', '')}</b> ({weight}г)\n"
                    f"   🔥 {cal} ккал | 🥩 {prot}г | 🧈 {fat}г | 🍞 {carb}г\n"
                )

            await session.commit()
            response_text += (
                f"\n📊 <b>Разом за прийом:</b> {round(new_meal.total_calories, 1)} ккал"
            )

            await message.reply(
                response_text, reply_markup=get_edit_meal_keyboard(added_items)
            )
        else:
            await status_msg.edit_text(
                "❌ На жаль, я не зміг розпізнати їжу на цьому фото."
            )


# ДОДАЛИ StateFilter(default_state)
@router.message(F.text & ~F.text.startswith("/"), StateFilter(default_state))
async def handle_food_text(
    message: Message, bot: Bot, state: FSMContext, session: AsyncSession
):
    if not message.text or not message.from_user:
        return

    status_msg = await message.reply("🧠 <b>Аналізую твій запис...</b>")
    await bot.send_chat_action(chat_id=message.chat.id, action="typing")

    items = await analyze_food_text(message.text)

    if items:
        await status_msg.delete()

        user_stmt = select(User).where(User.telegram_id == message.from_user.id)
        db_user = (await session.execute(user_stmt)).scalar_one_or_none()
        if not db_user:
            await message.reply(
                "❌ Я не знайшов тебе у базі. Будь ласка, натисни /start."
            )
            return

        new_meal = Meal(
            user_id=db_user.id,
            total_calories=0.0,
            total_protein=0.0,
            total_fat=0.0,
            total_carbs=0.0,
        )
        session.add(new_meal)
        await session.flush()

        response_text = "✅ <b>Записано у щоденник:</b>\n\n"
        added_items = []  # Оголошуємо список перед циклом (правильний підхід)

        for item in items:
            if not isinstance(item, dict):
                continue

            amount = float(item.get("amount", 1.0))
            grams_per_unit = float(item.get("grams_per_unit", 100.0))

            # Розраховуємо фінальну вагу в грамах
            weight = round(amount * grams_per_unit, 1)
            multiplier = weight / 100.00

            cal = round(item.get("calories_per_100g", 0) * multiplier, 1)
            prot = round(item.get("protein_per_100g", 0) * multiplier, 1)
            fat = round(item.get("fat_per_100g", 0) * multiplier, 1)
            carb = round(item.get("carbs_per_100g", 0) * multiplier, 1)

            new_meal.total_calories += cal
            new_meal.total_protein += prot
            new_meal.total_fat += fat
            new_meal.total_carbs += carb

            prod_stmt = select(Product).where(
                Product.barcode == item.get("barcode", "")
            )
            db_product = (await session.execute(prod_stmt)).scalar_one_or_none()

            if not db_product:
                db_product = Product(
                    name=item.get("name", "Невідомо"),
                    brand=item.get("brand", "AI"),
                    barcode=item.get("barcode", ""),
                    calories_per_100g=item.get("calories_per_100g", 0),
                    protein_per_100g=item.get("protein_per_100g", 0),
                    fat_per_100g=item.get("fat_per_100g", 0),
                    carbs_per_100g=item.get("carbs_per_100g", 0),
                    source=item.get("source", "ai"),
                )
                session.add(db_product)
                await session.flush()

            meal_item = MealItem(
                meal_id=new_meal.id,
                product_id=db_product.id,
                food_name=db_product.name,
                grams=weight,
                calculated_calories=cal,
                calculated_protein=prot,
                calculated_fat=fat,
                calculated_carbs=carb,
            )
            session.add(meal_item)
            await session.flush()

            # Збираємо дані для кнопок редагування
            added_items.append({"id": meal_item.id, "name": meal_item.food_name})

            response_text += (
                f"🍽 <b>{item.get('name', '')}</b> ({weight}г)\n"
                f"   🔥 {cal} ккал | 🥩 {prot}г | 🧈 {fat}г | 🍞 {carb}г\n"
            )

        await session.commit()

        response_text += (
            f"\n📊 <b>Разом за прийом:</b> {round(new_meal.total_calories, 1)} ккал"
        )

        # Відправляємо кнопки
        await message.reply(
            response_text, reply_markup=get_edit_meal_keyboard(added_items)
        )

    else:
        await status_msg.edit_text(
            "❌ Не вдалося розпізнати їжу з тексту. Спробуй написати конкретніше."
        )


@router.message(F.voice, StateFilter(default_state))
async def handle_food_voice(
    message: Message, bot: Bot, state: FSMContext, session: AsyncSession
):
    if not message.voice or not message.from_user:
        return

    status_msg = await message.reply("🎧 <b>Слухаю твоє повідомлення...</b>")
    await bot.send_chat_action(chat_id=message.chat.id, action="typing")

    # 1. Завантажуємо голосове повідомлення в пам'ять
    file_in_memory = io.BytesIO()
    await bot.download(message.voice, destination=file_in_memory)
    voice_bytes = file_in_memory.getvalue()

    # 2. Відправляємо у Whisper для транскрибації
    transcribed_text = await transcribe_voice(voice_bytes)

    if not transcribed_text:
        await status_msg.edit_text(
            "❌ Не вдалося розпізнати голос. Спробуй ще раз або напиши текстом."
        )
        return

    await status_msg.edit_text(
        f"🗣 <b>Ти сказав:</b> <i>«{transcribed_text}»</i>\n\n🧠 <b>Аналізую...</b>"
    )

    # 3. Відправляємо розпізнаний текст у наш AI-нутриціолог (Level 2)
    items = await analyze_food_text(transcribed_text)

    if items:
        await status_msg.delete()

        # --- ПОЧАТОК ЛОГІКИ ЗБЕРЕЖЕННЯ (така ж як у тексті) ---
        user_stmt = select(User).where(User.telegram_id == message.from_user.id)
        db_user = (await session.execute(user_stmt)).scalar_one_or_none()
        if not db_user:
            await message.reply(
                "❌ Я не знайшов тебе у базі. Будь ласка, натисни /start."
            )
            return

        new_meal = Meal(
            user_id=db_user.id,
            total_calories=0.0,
            total_protein=0.0,
            total_fat=0.0,
            total_carbs=0.0,
        )
        session.add(new_meal)
        await session.flush()

        response_text = "✅ <b>Записано у щоденник:</b>\n\n"
        added_items = []

        for item in items:
            if not isinstance(item, dict):
                continue

            # --- НОВА НАДІЙНА МАТЕМАТИКА НА PYTHON ---
            amount = float(item.get("amount", 1.0))
            grams_per_unit = float(item.get("grams_per_unit", 100.0))

            # Розраховуємо фінальну вагу в грамах
            weight = round(amount * grams_per_unit, 1)
            multiplier = weight / 100.0

            cal = round(item.get("calories_per_100g", 0) * multiplier, 1)
            prot = round(item.get("protein_per_100g", 0) * multiplier, 1)
            fat = round(item.get("fat_per_100g", 0) * multiplier, 1)
            carb = round(item.get("carbs_per_100g", 0) * multiplier, 1)

            new_meal.total_calories += cal
            new_meal.total_protein += prot
            new_meal.total_fat += fat
            new_meal.total_carbs += carb

            prod_stmt = select(Product).where(
                Product.barcode == item.get("barcode", "")
            )
            db_product = (await session.execute(prod_stmt)).scalar_one_or_none()

            if not db_product:
                db_product = Product(
                    name=item.get("name", "Невідомо"),
                    brand=item.get("brand", "AI"),
                    barcode=item.get("barcode", ""),
                    calories_per_100g=item.get("calories_per_100g", 0),
                    protein_per_100g=item.get("protein_per_100g", 0),
                    fat_per_100g=item.get("fat_per_100g", 0),
                    carbs_per_100g=item.get("carbs_per_100g", 0),
                    source=item.get("source", "ai_voice"),
                )
                session.add(db_product)
                await session.flush()

            meal_item = MealItem(
                meal_id=new_meal.id,
                product_id=db_product.id,
                food_name=db_product.name,
                grams=weight,
                calculated_calories=cal,
                calculated_protein=prot,
                calculated_fat=fat,
                calculated_carbs=carb,
            )
            session.add(meal_item)
            await session.flush()

            added_items.append({"id": meal_item.id, "name": meal_item.food_name})

            response_text += (
                f"🍽 <b>{item.get('name', '')}</b> ({weight}г)\n"
                f"   🔥 {cal} ккал | 🥩 {prot}г | 🧈 {fat}г | 🍞 {carb}г\n"
            )

        await session.commit()
        response_text += (
            f"\n📊 <b>Разом за прийом:</b> {round(new_meal.total_calories, 1)} ккал"
        )
        await message.reply(
            response_text, reply_markup=get_edit_meal_keyboard(added_items)
        )
        # --- КІНЕЦЬ ЛОГІКИ ЗБЕРЕЖЕННЯ ---

    else:
        await status_msg.edit_text(
            "❌ Не вдалося розпізнати їжу. Спробуй сказати конкретніше."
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


# ================= РЕДАГУВАННЯ ВАГИ =================


@router.callback_query(F.data.startswith("edit_weight_"))
async def process_edit_weight_btn(callback: CallbackQuery, state: FSMContext):
    if not callback.data or not isinstance(callback.message, Message):
        return

    item_id = int(callback.data.replace("edit_weight_", ""))

    # Зберігаємо ID продукту в стан і чекаємо на текст
    await state.update_data(edit_item_id=item_id)
    await state.set_state(EditWeightState.waiting_for_new_weight)

    await callback.message.reply(
        "✍️ Напиши правильну вагу в грамах (тільки цифру, наприклад: 250):"
    )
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
        await message.reply("❌ Будь ласка, введи коректне число (наприклад: 250).")
        return

    data = await state.get_data()
    item_id = data.get("edit_item_id")

    if not item_id:
        await state.clear()
        return

    # 1. Знаходимо запис про їжу (MealItem) та базовий продукт (Product)
    item_stmt = select(MealItem).where(MealItem.id == item_id)
    meal_item = (await session.execute(item_stmt)).scalar_one_or_none()

    if not meal_item:
        await message.reply("❌ Запис не знайдено.")
        await state.clear()
        return

    prod_stmt = select(Product).where(Product.id == meal_item.product_id)
    db_product = (await session.execute(prod_stmt)).scalar_one_or_none()

    meal_stmt = select(Meal).where(Meal.id == meal_item.meal_id)
    meal = (await session.execute(meal_stmt)).scalar_one_or_none()

    if db_product and meal:
        # 2. Віднімаємо СТАРІ значення від загального прийому їжі
        meal.total_calories -= meal_item.calculated_calories
        meal.total_protein -= meal_item.calculated_protein
        meal.total_fat -= meal_item.calculated_fat
        meal.total_carbs -= meal_item.calculated_carbs

        # 3. Розраховуємо НОВІ значення на основі нової ваги
        multiplier = new_weight / 100.0
        new_cal = round(db_product.calories_per_100g * multiplier, 1)
        new_prot = round(db_product.protein_per_100g * multiplier, 1)
        new_fat = round(db_product.fat_per_100g * multiplier, 1)
        new_carb = round(db_product.carbs_per_100g * multiplier, 1)

        # 4. Оновлюємо MealItem
        meal_item.grams = new_weight
        meal_item.calculated_calories = new_cal
        meal_item.calculated_protein = new_prot
        meal_item.calculated_fat = new_fat
        meal_item.calculated_carbs = new_carb

        # 5. Додаємо НОВІ значення до загального прийому їжі
        meal.total_calories += new_cal
        meal.total_protein += new_prot
        meal.total_fat += new_fat
        meal.total_carbs += new_carb

        await session.commit()

        await message.reply(
            f"✅ Вагу для <b>{meal_item.food_name}</b> оновлено на {new_weight}г!\n"
            f"Нова калорійність: {new_cal} ккал."
        )

    await state.clear()
