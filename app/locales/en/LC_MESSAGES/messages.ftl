start-welcome = 👋 <b>Hi! I'm your OptiFood AI assistant.</b>
    🍏 Send me a photo of a food label or just write what you ate.
    📊 Press /history to view your stats for today.

meal-saved = ✅ <b>{ $prefix } saved to diary:</b>
total-per-meal = 📊 <b>Meal total:</b> { $cals } kcal | 🥩 { $prot }g | 🧈 { $fat }g | 🍞 { $carb }g
error-recognition = ❌ Could not recognize the food. Try describing it differently.

# --- Common commands (common.py) ---
settings-prompt = 🎯 <b>Goal Settings</b>
    Enter your daily calorie goal (e.g.: 2000):
settings-invalid-goal = ❌ Please enter a valid calorie number (from 500 to 20000).
settings-success = ✅ Your daily goal has been successfully set to: <b>{ $goal } kcal</b>!
settings-error = ❌ An error occurred. Please try pressing /start first.

log-user-not-found = ❌ I couldn't find you in the database. Please press /start.
log-no-meals = 🍽 <b>You haven't logged anything today yet.</b>
    Send me a food description or a photo!
log-stats = 📊 <b>Your stats for today ({ $date }):</b>
    
    🎯 <b>Progress:</b> [{ $progress }] { $percent }%
    🔥 <b>Calories:</b> { $total_cal } / { $goal } kcal
    🍽 <b>Remaining:</b> { $left_cal } kcal
    
    🥩 <b>Proteins:</b> { $total_prot } g
    🧈 <b>Fats:</b> { $total_fat } g
    🍞 <b>Carbs:</b> { $total_carb } g

cancel-no-active = 🤷‍♂️ No active processes to cancel.
cancel-success = 🚫 <b>Action canceled.</b>
    You can send a new photo or text.

# --- Food and processes (food.py) ---
status-analyzing-photo = 🔍 <b>Analyzing photo... (up to 15 seconds)</b>
status-analyzing-text = 🧠 <b>Analyzing your log...</b>
status-listening-voice = 🎧 <b>Listening to the voice message...</b>
status-timeout = ⏳ <b>The system is overloaded or an error occurred.</b>
    Your request took too long to process. Please try again later.

weight-prompt = ✍️ <b>Enter the weight in grams (e.g., 150):</b>
weight-invalid = ❌ Please enter a valid number.
data-lost = ❌ Data lost.
save-error = ❌ Error saving data.

edit-weight-prompt = ✍️ <b>Enter new weight (grams):</b>
edit-not-found = ❌ Could not find the record to edit.
edit-success = ✅ Updated: <b>{ $name }</b> is now { $weight }g
edit-error = ❌ Failed to update.

save-success-detailed = ✅ <b>Saved!</b>
    
    🍏 <b>{ $name }</b> ({ $weight }g)
    🔥 { $cal } kcal | 🥩 { $prot }g | 🧈 { $fat }g | 🍞 { $carb }g

save-success-short = ✅ Saved: <b>{ $name }</b> ({ $weight }g)

# --- Keyboards ---
kb-weight-pack = ⚖️ { $weight }g (Package)
kb-weight-custom = ✍️ Enter custom weight
kb-edit-weight = ✏️ Edit weight: { $name }
kb-weight-50 = ⚖️ 50g
kb-weight-100 = ⚖️ 100g
kb-weight-200 = ⚖️ 200g
kb-weight-300 = ⚖️ 300g

# --- Workers (tasks.py) ---
voice-transcribed = 🗣 <b>You said:</b> <i>"{ $text }"</i>

barcode-found = 🍏 <b>{ $name }</b> ({ $brand })
    
    📊 <b>На 100г:</b>
    🔥 { $cal } ккал | 🥩 { $prot }г | 🧈 { $fat }г | 🍞 { $carb }г
    
    👇 <b>Обери вагу, яку ти з'їв:</b>

error-barcode-not-found = 🔍 Barcode <code>{ $barcode }</code> not found.
error-user-not-found = ❌ I couldn't find you in the database. Press /start.

error-internal-text = ❌ An internal error occurred while processing text.
error-internal-voice = ❌ An internal error occurred while processing audio.
error-internal-image = ❌ An internal error occurred while processing the photo.
meal-item-row = 🍽 <b>{ $name }</b> ({ $weight }g)
   🔥 { $cal } kcal | 🥩 { $prot }g | 🧈 { $fat }g | 🍞 { $carb }g
kb-cancel = ❌ Cancel
fallback-brand-ai = 🤖 AI
fallback-unknown-product = ❓ Unknown Product
start-welcome-new = Hello! I am OptiFood AI. Let's set up your goals. Use the /profile command.
start-welcome-back = Welcome back! I'm ready to log your meals. Send me a text, photo, or voice message.
error-user_not_found = ⚠️ **Profile not found.**
    It seems you are not registered yet or your data has been updated.
    Please press /start to set up your account and get started! 🍎
meal-updated = 🔄 <b>Meal updated:</b>
# Помилки розпізнавання (проблема в даних)
error-recognition_failed = ❌ Не вдалося розпізнати їжу. Спробуй описати інакше або перевір мікрофон.
error-no_valid_items = ❌ У запиті не знайдено жодного продукту.
error-vision_recognition_failed = 🤷‍♂️ На жаль, штучний інтелект не зміг розпізнати їжу на цьому фото. Спробуй зробити більш чіткий знімок або опиши страву текстом.
# Системні помилки (проблема в коді/сервері)
error-internal_error = ❌ Ой! Щось пішло не так на наших серверах. Ми вже це лагодимо, спробуй за хвилину.
error-data_integrity_error = ❌ Помилка цілісності даних. Зверніться в підтримку.
kb-correct-product = ✏️ Wrong name: { $name }

correct-product-prompt =
    ✏️ <b>Enter the correct product name</b>

    I'll find it in the database or ask AI.
    The portion weight will remain the same.

correct-product-text-only = ✏️ Please enter the product name as text.