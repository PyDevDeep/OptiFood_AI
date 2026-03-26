## --- Секція: Привітання та Онбординг ---

start-welcome = 👋 <b>Привіт! Я твій OptiFood AI помічник.</b>
    🍏 Надішли мені фото етикетки або просто напиши, що ти з'їв.
    📊 Натисни /history, щоб подивитися свою статистику за сьогодні.

start-welcome-new = 👋 <b>Привіт! Я OptiFood AI.</b> Давай налаштуємо твої цілі. Використай команду /profile.

start-welcome-back = <b>З поверненням!</b> Я готовий записувати твої прийоми їжі. Відправ мені текст, фото або голосове повідомлення.

## --- Секція: Налаштування профілю ---

settings-profile = 🎯 <b>Налаштування цілей</b>
    Введи свою денну норму калорій (наприклад: 2000):

settings-invalid-goal = ❌ Будь ласка, введи реальне число калорій (від 500 до 20000).

settings-success = ✅ Твою денну норму успішно встановлено: <b>{ $goal } ккал</b>!

settings-error = ❌ Виникла помилка. Спробуй спочатку натиснути /start.

## --- Секція: Логування їжі (Аналіз та збереження) ---

status-analyzing-photo = 🔍 <b>Аналізую фото...</b> (це може зайняти до 15 секунд)
status-analyzing-text = 🧠 <b>Аналізую твій запис...</b>
status-listening-voice = 🎧 <b>Слухаю повідомлення...</b>

voice-transcribed = 🗣 <b>Ти сказав:</b> <i>«{ $text }»</i>

barcode-found = 🍏 <b>{ $name }</b> ({ $brand })
    📊 <b>На 100г:</b>
    🔥 { $cal } ккал | 🥩 { $prot }г | 🧈 { $fat }г | 🍞 { $carb }г
    👇 <b>Обери вагу, яку ти з'їв:</b>

meal-saved = ✅ <b>{ $prefix } записано у щоденник:</b>

save-success-detailed = ✅ <b>Записано!</b>
    🍏 <b>{ $name }</b> ({ $weight }г)
    🔥 { $cal } ккал | 🥩 { $prot }г | 🧈 { $fat }г | 🍞 { $carb }г

save-success-short = ✅ Записано: <b>{ $name }</b> ({ $weight }г)

meal-updated = 🔄 <b>Оновлено прийом їжі:</b>

meal-item-detailed = 🍽 <b>{ $name }</b> ({ $weight }г)
    🔥 { $cal } ккал
    🥩 { $prot }г | 🧈 { $fat }г
    🥨 Вуглеводи (Net): { $carb }г
    🌿 Клітковина: { $fiber }г{ $alcohol_str }

meal-saved-single = ✅ <b>Запис додано:</b>

meal-saved-multi = ✅ <b>Додано до щоденника:</b>

total-per-meal-detailed = 📊 <b>Разом за прийом: { $cals } ккал</b>
    🥩 Білки: { $prot }г | 🧈 Жири: { $fat }г
    🥨 Вуглеводи (Net): { $carb }г
    🌿 Клітковина: { $fiber }г{ $alcohol_str }

meal-item-row-short = • { $name } ({ $weight }г) — { $cal } ккал

meal-updated-single = ✏️ <b>Запис оновлено:</b>
meal-updated-multi = ✏️ <b>Щоденник оновлено:</b>

## --- Секція: Статистика та Історія ---

history-user-not-found = ❌ Я не знайшов тебе у базі. Будь ласка, натисни /start.

history-no-meals = 🍽 <b>Сьогодні ти ще нічого не записував.</b>
    Надішли мені опис їжі або фото!

history-stats = 📊 <b>Твоя статистика за сьогодні ({ $date }):</b>
    🎯 <b>Прогрес:</b> [{ $progress }] { $percent }%
    🔥 <b>Калорії:</b> { $total_cal } / { $goal } ккал
    🍽 <b>Залишилось:</b> { $left_cal } ккал
    🥩 <b>Білки:</b> { $total_prot } г
    🧈 <b>Жири:</b> { $total_fat } г
    🍞 <b>Вуглеводи:</b> { $total_carb } г

## --- Секція: Редагування та Дії ---

weight-prompt = ✍️ <b>Введи вагу в грамах (наприклад, 150):</b>
weight-invalid = ❌ Введи коректне число.

edit-weight-prompt = ✍️ <b>Введи нову вагу (грами):</b>
edit-not-found = ❌ Не вдалося знайти запис для редагування.
edit-success = ✅ Оновлено: <b>{ $name }</b> тепер { $weight }г
edit-error = ❌ Не вдалося оновити.

correct-product-prompt = ✏️ <b>Введи правильну назву продукту</b>
    Я знайду його в базі або запитаю AI. Вага порції залишиться незмінною.

correct-product-text-only = ✏️ Будь ласка, введи назву продукту текстом.

cancel-no-active = 🤷‍♂️ Немає активних процесів для скасування.
cancel-success = 🚫 <b>Дію скасовано.</b>

item-deleted = 🗑 Продукт видалено.
meal-deleted-completely = 🚫 Всі продукти видалено. Прийом їжі скасовано.

## --- Секція: Помилки ---

error-recognition-failed = ❌ Не вдалося розпізнати їжу. Спробуй описати інакше.
error-vision-failed = 🤷‍♂️ AI не зміг розпізнати їжу на фото. Зроби чіткіший знімок або напиши текстом.
error-barcode-not-found = 🔍 Штрих-код <code>{ $barcode }</code> не знайдено.
error-no-items = ❌ У запиті не знайдено жодного продукту.
error-timeout = ⏳ Система перевантажена. Спробуй ще раз за хвилину.
error-voice-too-long = ⚠️ Голосове повідомлення занадто довге.
error-data-integrity = ❌ Помилка цілісності даних.
error-internal-error = ⚙️ Сталася технічна помилка. Ми вже працюємо над її виправленням.
error-unknown = ❌ Сталася невідома помилка.
error-replace-failed = ❌ Не вдалося замінити запис

## --- Секція: Клавіатури ---

kb-weight-pack = ⚖️ { $weight }г (Упаковка)
kb-weight-custom = ✍️ Ввести іншу вагу
kb-edit-weight = ✏️ Вага: { $name }
kb-weight-50 = ⚖️ 50г
kb-weight-100 = ⚖️ 100г
kb-weight-200 = ⚖️ 200г
kb-weight-300 = ⚖️ 300г
kb-cancel = ❌ Скасувати
kb-back = ⬅️ Назад
kb-delete-item = 🗑 Видалити
kb-correct-product = ✏️ Назва невірна: { $name }
kb-correct-products-change = 🔄 Змінити
kb-correct-products = 🔄 Виправити продукт

## --- Секція: Заглушки ---

fallback-brand-ai = 🤖 Штучний інтелект
fallback-unknown-product = ❓ Невідомий продукт

## --- Section: Admin ---

admin-err-no-user = ❌ Неможливо визначити користувача з цього повідомлення.
admin-err-bot-premium = ❌ Не можна видати преміум боту.
admin-err-format-reply = ❌ Формат при реплаї: /give_premium [дні]
admin-err-format-manual = ❌ Формат: /give_premium [ID або @username] [дні]
admin-err-invalid-id = ❌ Некоректний ідентифікатор.
admin-err-invalid-days = ❌ Кількість днів має бути цілим числом.
admin-success-premium = ✅ Користувачу { $ident_str } видано преміум до { $date }.
admin-err-user-not-found = ❌ Користувача не знайдено в базі.

## --- Section: Subscriptions ---

quota-exceeded = ❌ Ліміт вичерпано. Ти використав { $limit } з { $limit } спроб для цього типу повідомлень.
    💳 Онови підписку до Premium, щоб зняти обмеження.
kb-buy-premium = 💎 Придбати Premium

## --- Section: User Profile ---

profile-prompt = 👤 Налаштування твого профілю:
save-error = ❌ Не вдалося зберегти дані. Спробуй ще раз.
data-lost = ⚠️ Частину даних могло бути втрачено через технічний збій.
prompt-add-food = 🍏 Надішли мені фото етикетки або просто напиши чи скажи, що ти з'їв.

settings-menu-text = ⚙️ <b>Налаштування</b>
    Оберіть розділ для керування вашим профілем та параметрами бота:

kb-notifications = Сповіщення
kb-language = Змінити мову
kb-profile = Мій профіль
kb-premium = Premium / Підписка

menu-add-food = Додати їжу
menu-mentor = Ментор / Поради
menu-weight = Вага
kb-edit-records = Редагувати записи
menu-dashboard = Дашборд за день
menu-settings = Налаштування
premium-promo = 💎 <b>OptiFood Premium</b>
    
    Зніми всі обмеження та отримай максимум:
    • Безлімітне розпізнавання фото
    • Безлімітні голосові повідомлення
    • Пріоритетна підтримка
kb-edit-records = Редагувати записи
kb-back-to-stats = ⬅️ Назад до статистики
daily-log-header = 🍽 Сьогоднішні записи:

error-item-not-found = ❌ Запис не знайдено або вже видалено.
item-deleted = 🗑 Запис видалено.

kb-stat-day = День
kb-stat-week = 7 Днів
kb-stat-month = 30 Днів

stats-title-day = 📊 Статистика ({ $date })
stats-title-week = 📊 Середнє за 7 днів ({ $date })
stats-title-month = 📊 Середнє за 30 днів ({ $date })

history-stats =
    { $title }
    
    🔥 Калорії: { $total_cal } / { $goal } kcal
    📈 Прогрес: [{ $progress }] { $percent }%
    
    🥩 Білки: { $total_prot }г
    🧈 Жири: { $total_fat }г
    🍞 Вуглеводи (Net): { $net_carb }г
       └ Клітковина: { $fiber }г (враховано 🌿)
    
    🍷 Алкоголь: { $alcohol } kcal
    (винесено окремо, не входить у макроси)