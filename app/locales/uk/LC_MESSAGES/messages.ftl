start-welcome = 👋 <b>Привіт! Я твій OptiFood AI помічник.</b>

    🍏 Надішли мені фото етикетки або просто напиши, що ти з'їв.
    📊 Натисни /log, щоб подивитися свою статистику за сьогодні.

meal-saved = ✅ <b>{ $prefix } записано у щоденник:</b>
total-per-meal = 📊 <b>Разом за прийом:</b> { $cals } ккал | 🥩 { $prot }г | 🧈 { $fat }г | 🍞 { $carb }г
error-recognition = ❌ Не вдалося розпізнати їжу. Спробуй описати інакше.
# --- Спільні команди (common.py) ---
settings-prompt = 🎯 <b>Налаштування цілей</b>
    
    Введи свою денну норму калорій (наприклад: 2000):
settings-invalid-goal = ❌ Будь ласка, введи реальне число калорій (від 500 до 20000).
settings-success = ✅ Твою денну норму успішно встановлено: <b>{ $goal } ккал</b>!
settings-error = ❌ Виникла помилка. Спробуй спочатку натиснути /start.

log-user-not-found = ❌ Я не знайшов тебе у базі. Будь ласка, натисни /start.
log-no-meals = 🍽 <b>Сьогодні ти ще нічого не записував.</b>
    Надішли мені опис їжі або фото!
log-stats = 📊 <b>Твоя статистика за сьогодні ({ $date }):</b>
    
    🎯 <b>Прогрес:</b> [{ $progress }] { $percent }%
    🔥 <b>Калорії:</b> { $total_cal } / { $goal } ккал
    🍽 <b>Залишилось:</b> { $left_cal } ккал
    
    🥩 <b>Білки:</b> { $total_prot } г
    🧈 <b>Жири:</b> { $total_fat } г
    🍞 <b>Вуглеводи:</b> { $total_carb } г

cancel-no-active = 🤷‍♂️ Немає активних процесів для скасування.
cancel-success = 🚫 <b>Дію скасовано.</b>
    Можеш відправити нове фото або текст.

# --- Харчування та процеси (food.py) ---
status-analyzing-photo = 🔍 <b>Аналізую фото... (до 15 секунд)</b>
status-analyzing-text = 🧠 <b>Аналізую твій запис...</b>
status-listening-voice = 🎧 <b>Слухаю повідомлення...</b>
status-timeout = ⏳ <b>Система перевантажена або сталася помилка.</b>
    Твій запит оброблявся занадто довго. Будь ласка, спробуй ще раз пізніше.

weight-prompt = ✍️ <b>Введи вагу в грамах (наприклад, 150):</b>
weight-invalid = ❌ Введи коректне число.
data-lost = ❌ Дані втрачено.
save-error = ❌ Помилка збереження.

edit-weight-prompt = ✍️ <b>Введи нову вагу (грами):</b>
edit-not-found = ❌ Не вдалося знайти запис для редагування.
edit-success = ✅ Оновлено: <b>{ $name }</b> тепер { $weight }г
edit-error = ❌ Не вдалося оновити.

save-success-detailed = ✅ <b>Записано!</b>
    
    🍏 <b>{ $name }</b> ({ $weight }г)
    🔥 { $cal } ккал | 🥩 { $prot }г | 🧈 { $fat }г | 🍞 { $carb }г

save-success-short = ✅ Записано: <b>{ $name }</b> ({ $weight }г)

# --- Клавіатури ---
kb-weight-pack = ⚖️ { $weight }г (Упаковка)
kb-weight-custom = ✍️ Ввести іншу вагу
kb-edit-weight = ✏️ Змінити вагу: { $name }
kb-weight-50 = ⚖️ 50г
kb-weight-100 = ⚖️ 100г
kb-weight-200 = ⚖️ 200г
kb-weight-300 = ⚖️ 300г


# --- Воркери (tasks.py) ---
voice-transcribed = 🗣 <b>Ти сказав:</b> <i>«{ $text }»</i>

barcode-found = 🍏 <b>{ $name }</b> ({ $brand })
    
    📊 <b>На 100г:</b>
    🔥 { $cal } ккал | 🥩 { $prot }г | 🧈 { $fat }г | 🍞 { $carb }г
    
    👇 <b>Обери вагу, яку ти з'їв:</b>

error-barcode-not-found = 🔍 Штрих-код <code>{ $barcode }</code> не знайдено.
error-user-not-found = ❌ Я не знайшов тебе у базі. Натисни /start.

error-internal-text = ❌ Виникла внутрішня помилка при обробці тексту.
error-internal-voice = ❌ Виникла внутрішня помилка при обробці аудіо.
error-internal-image = ❌ Виникла внутрішня помилка при обробці фото.
meal-item-row = 🍽 <b>{ $name }</b> ({ $weight }г)
   🔥 { $cal } ккал | 🥩 { $prot }г | 🧈 { $fat }г | 🍞 { $carb }г
error-recognition_failed = ❌ Не вдалося розпізнати їжу. Впевнений, що це можна їсти? Спробуй описати інакше.
kb-cancel = ❌ Скасувати
fallback-brand-ai = 🤖 Штучний інтелект
fallback-unknown-product = ❓ Невідомий продукт
start-welcome-new = Привіт! Я OptiFood AI. Давай налаштуємо твої цілі. Використай команду /settings.
start-welcome-back = З поверненням! Я готовий записувати твої прийоми їжі. Відправ мені текст, фото або голосове повідомлення.
error-user_not_found = ⚠️ **Профіль не знайдено.**
    Здається, ви ще не зареєстровані або ваші дані було оновлено.
    Будь ласка, натисніть /start, щоб ми могли налаштувати ваш кабінет і розпочати роботу! 🍎
meal-updated = 🔄 <b>Оновлено прийом їжі:</b>
error-vision_recognition_failed = 🤷‍♂️ На жаль, штучний інтелект не зміг розпізнати їжу на цьому фото. Спробуй зробити більш чіткий знімок або опиши страву текстом.