admin-err-bot-premium = ❌ Не можна видати преміум боту.
admin-err-format-manual = ❌ Формат: /give_premium [ID або @username] [дні]
admin-err-format-reply = ❌ Формат при реплаї: /give_premium [дні]
admin-err-invalid-days = ❌ Кількість днів має бути цілим числом.
admin-err-invalid-id = ❌ Некоректний ідентифікатор.
admin-err-no-user = ❌ Неможливо визначити користувача з цього повідомлення.
admin-err-user-not-found = ❌ Користувача не знайдено в базі.
admin-success-premium = ✅ Користувачу { $ident_str } видано преміум до { $date }.

barcode-found = 🍏 <b>{ $name }</b> ({ $brand })
    📊 <b>На 100г:</b>
    🔥 { $cal } ккал | 🥩 { $prot }г | 🧈 { $fat }г | 🍞 { $carb }г
    👇 <b>Обери вагу, яку ти з'їв:</b>

cancel-no-active = 🤷‍♂️ Немає активних процесів для скасування.
cancel-success = 🚫 <b>Дію скасовано.</b>

correct-product-prompt = ✏️ <b>Введи правильну назву продукту</b>
    Я знайду його в базі або запитаю AI. Вага порції залишиться незмінною.
correct-product-text-only = ✏️ Будь ласка, введи назву продукту текстом.

daily-log-header = 🍽 Сьогоднішні записи:
data-lost = ⚠️ Частину даних могло бути втрачено через технічний збій.

edit-error = ❌ Не вдалося оновити.
edit-not-found = ❌ Не вдалося знайти запис для редагування.
edit-success = ✅ Оновлено: <b>{ $name }</b> тепер { $weight }г
edit-weight-prompt = ✍️ <b>Введи нову вагу (грами):</b>

error-barcode-not-found = 🔍 Штрих-код <code>{ $barcode }</code> не знайдено.
error-data-integrity = ❌ Помилка цілісності даних.
error-internal-error = ⚙️ Сталася технічна помилка. Ми вже працюємо над її виправленням.
error-item-not-found = ❌ Запис не знайдено або вже видалено.
error-no-items = ❌ У запиті не знайдено жодного продукту.
error-recognition-failed = ❌ Не вдалося розпізнати їжу. Спробуй описати інакше.
error-replace-failed = ❌ Не вдалося замінити запис
error-timeout = ⏳ Система перевантажена. Спробуй ще раз за хвилину.
error-unknown = ❌ Сталася невідома помилка.
error-vision-failed = 🤷‍♂️ AI не зміг розпізнати їжу на фото. Зроби чіткіший знімок або напиши текстом.
error-voice-too-long = ⚠️ Голосове повідомлення занадто довге.

fallback-brand-ai = 🤖 Штучний інтелект
fallback-unknown-product = ❓ Невідомий продукт

history-no-meals = 🍽 <b>Сьогодні ти ще нічого не записував.</b>
    Надішли мені опис їжі або фото!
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
history-user-not-found = ❌ Я не знайшов тебе у базі. Будь ласка, натисни /start.

item-deleted = 🗑 Продукт видалено.

kb-back = ⬅️ Назад
kb-back-to-stats = ⬅️ Назад до статистики
kb-buy-premium = 💎 Придбати Premium
kb-cancel = ❌ Скасувати
kb-correct-product = ✏️ Назва невірна: { $name }
kb-correct-products = 🔄 Виправити продукт
kb-correct-products-change = 🔄 Змінити
kb-delete-item = 🗑 Видалити
kb-edit-records = Редагувати записи
kb-edit-weight = ✏️ Вага: { $name }
kb-language = Змінити мову
kb-notifications = Сповіщення
kb-premium = Premium / Підписка
kb-profile = Мій профіль
kb-set-goal = 🎯 Встановити ціль
kb-stat-day = День
kb-stat-month = 30 Днів
kb-stat-week = 7 Днів
kb-weight-100 = ⚖️ 100г
kb-weight-200 = ⚖️ 200г
kb-weight-300 = ⚖️ 300г
kb-weight-50 = ⚖️ 50г
kb-weight-custom = ✍️ Ввести іншу вагу
kb-weight-pack = ⚖️ { $weight }г (Упаковка)

meal-deleted-completely = 🚫 Всі продукти видалено. Прийом їжі скасовано.
meal-item-detailed = 🍽 <b>{ $name }</b> ({ $weight }г)
    🔥 { $cal } ккал
    🥩 { $prot }г | 🧈 { $fat }г
    🥨 Вуглеводи (Net): { $carb }г
    🌿 Клітковина: { $fiber }г{ $alcohol_str }
meal-item-row-short = • { $name } ({ $weight }г) — { $cal } ккал
meal-saved = ✅ <b>{ $prefix } записано у щоденник:</b>
meal-saved-multi = ✅ <b>Додано до щоденника:</b>
meal-saved-single = ✅ <b>Запис додано:</b>
meal-updated = 🔄 <b>Оновлено прийом їжі:</b>
meal-updated-multi = ✏️ <b>Щоденник оновлено:</b>
meal-updated-single = ✏️ <b>Запис оновлено:</b>

menu-add-food = Додати їжу
menu-dashboard = Дашборд за день
menu-mentor = Ментор / Поради
menu-settings = Налаштування
menu-weight = Вага

premium-promo = 💎 <b>OptiFood Premium</b>
    
    Зніми всі обмеження та отримай максимум:
    • Безлімітне розпізнавання фото
    • Безлімітні голосові повідомлення
    • Пріоритетна підтримка

profile-prompt1 = 👤 Налаштування твого профілю:
prompt-add-food = 🍏 Надішли мені фото етикетки або просто напиши чи скажи, що ти з'їв.

quota-exceeded = ❌ Ліміт вичерпано. Ти використав { $limit } з { $limit } спроб для цього типу повідомлень.
    💳 Онови підписку до Premium, щоб зняти обмеження.

save-error = ❌ Не вдалося зберегти дані. Спробуй ще раз.
save-success-detailed = ✅ <b>Записано!</b>
    🍏 <b>{ $name }</b> ({ $weight }г)
    🔥 { $cal } ккал | 🥩 { $prot }г | 🧈 { $fat }г | 🍞 { $carb }г
save-success-short = ✅ Записано: <b>{ $name }</b> ({ $weight }г)

settings-error = ❌ Виникла помилка. Спробуй спочатку натиснути /start.
settings-invalid-goal = ❌ Будь ласка, введи реальне число калорій (від 500 до 20000).
settings-menu-text = ⚙️ <b>Налаштування</b>
    Оберіть розділ для керування вашим профілем та параметрами бота:
profile-prompt = 🎯 <b>Налаштування цілей</b>
    Введи свою денну норму калорій (наприклад: 2000):
settings-success = ✅ Твою денну норму успішно встановлено: <b>{ $goal } ккал</b>!

start-goal-suggestion = ⚙️ Для точної статистики давай одразу налаштуємо твою денну норму калорій:
start-welcome = 👋 <b>Привіт! Я твій OptiFood AI помічник.</b>
    🍏 Надішли мені фото етикетки або просто напиши, що ти з'їв.
    🎯 Давай налаштуємо твої цілі. Використай команду /profile.
start-welcome-back = <b>З поверненням!</b> Я готовий записувати твої прийоми їжі. Відправ мені текст, фото або голосове повідомлення.
start-welcome-new = 👋 <b>Привіт! Я OptiFood AI.</b> Давай налаштуємо твої цілі. Використай команду /profile.

stats-title-day = 📊 Статистика ({ $date })
stats-title-month = 📊 Середнє за 30 днів ({ $date })
stats-title-week = 📊 Середнє за 7 днів ({ $date })

status-analyzing-photo = 🔍 <b>Аналізую фото...</b> (це може зайняти до 15 секунд)
status-analyzing-text = 🧠 <b>Аналізую твій запис...</b>
status-listening-voice = 🎧 <b>Слухаю повідомлення...</b>

total-per-meal-detailed = 📊 <b>Разом за прийом: { $cals } ккал</b>
    🥩 Білки: { $prot }г | 🧈 Жири: { $fat }г
    🥨 Вуглеводи (Net): { $carb }г
    🌿 Клітковина: { $fiber }г{ $alcohol_str }

voice-transcribed = 🗣 <b>Ти сказав:</b> <i>«{ $text }»</i>

weight-invalid = ❌ Введи коректне число.
weight-prompt = ✍️ <b>Введи вагу в грамах (наприклад, 150):</b>
mentor-analyzing = 🧠 Аналізую твій день. Чекай на діагноз...
mentor-error = ❌ Ментор тимчасово недоступний або не зміг проаналізувати дані. Спробуй пізніше.

mentor-result = 
    🧠 <b>ВЕРДИКТ:</b> { $verdict }
    
    🧊 <b>ГІРКА ПРАВДА:</b> { $cold_truth }
    
    ⚡ <b>ЩО РОБИТИ ДАЛІ:</b> { $next_step }
# Помилки доступу (IDOR захист)
error-access_denied = ❌ У вас немає доступу до цього запису
error-item_not_found = ❌ Запис не знайдено
error-meal_not_found = ❌ Прийом їжі не знайдено
error-user_not_found = ❌ Користувача не знайдено
meal-deleted = Прийом їжі успішно видалено
weight-updated = Вагу успішно оновлено