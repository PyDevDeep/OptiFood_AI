admin-err-bot-premium = ❌ Cannot give premium to a bot.
admin-err-format-manual = ❌ Format: /give_premium [ID or @username] [days]
admin-err-format-reply = ❌ Format for reply: /give_premium [days]
admin-err-invalid-days = ❌ Days must be an integer.
admin-err-invalid-id = ❌ Invalid identifier.
admin-err-no-user = ❌ Cannot determine user from this message.
admin-err-user-not-found = ❌ User not found in database.
admin-success-premium = ✅ User { $ident_str } granted premium until { $date }.

barcode-found = 🍏 <b>{ $name }</b> ({ $brand })
    📊 <b>Per 100g:</b>
    🔥 { $cal } kcal | 🥩 { $prot }g | 🧈 { $fat }g | 🍞 { $carb }g
    👇 <b>Select the weight you ate:</b>

cancel-no-active = 🤷‍♂️ No active processes to cancel.
cancel-success = 🚫 <b>Action cancelled.</b>

correct-product-prompt = ✏️ <b>Enter the correct product name</b>
    I'll find it in the database or ask AI. Portion weight will remain unchanged.
correct-product-text-only = ✏️ Please enter the product name in text.

daily-log-header = 🍽 Today's entries:
data-lost = ⚠️ Some data might have been lost due to a technical glitch.

edit-error = ❌ Failed to update.
edit-not-found = ❌ Could not find entry for editing.
edit-success = ✅ Updated: <b>{ $name }</b> is now { $weight }g
edit-weight-prompt = ✍️ <b>Enter new weight (grams):</b>

error-barcode-not-found = 🔍 Barcode <code>{ $barcode }</code> not found.
error-data-integrity = ❌ Data integrity error.
error-internal-error = ⚙️ A technical error occurred. We are working on a fix.
error-item-not-found = ❌ Entry not found or already deleted.
error-no-items = ❌ No products found in the request.
error-recognition-failed = ❌ Could not recognize food. Try describing it differently.
error-replace-failed = ❌ Failed to replace entry.
error-timeout = ⏳ System overloaded. Try again in a minute.
error-unknown = ❌ An unknown error occurred.
error-vision-failed = 🤷‍♂️ AI could not recognize food in the photo. Take a clearer shot or write in text.
error-voice-too-long = ⚠️ Voice message is too long.

fallback-brand-ai = 🤖 Artificial Intelligence
fallback-unknown-product = ❓ Unknown product

history-no-meals = 🍽 <b>You haven't recorded anything today.</b>
    Send me a food description or photo!
history-stats =
    { $title }
    
    🔥 Calories: { $total_cal } / { $goal } kcal
    📈 Progress: [{ $progress }] { $percent }%
    
    🥩 Protein: { $total_prot }g
    🧈 Fat: { $total_fat }g
    🍞 Carbs (Net): { $net_carb }g
       └ Fiber: { $fiber }g (accounted for 🌿)
    
    🍷 Alcohol: { $alcohol } kcal
    (listed separately, not included in macros)
history-user-not-found = ❌ I couldn't find you in the database. Please press /start.

item-deleted = 🗑 Product deleted.

kb-back = ⬅️ Back
kb-back-to-stats = ⬅️ Back to stats
kb-buy-premium = 💎 Buy Premium
kb-cancel = ❌ Cancel
kb-correct-product = ✏️ Name incorrect: { $name }
kb-correct-products = 🔄 Fix product
kb-correct-products-change = 🔄 Change
kb-delete-item = 🗑 Delete
kb-edit-records = Edit records
kb-edit-weight = ✏️ Weight: { $name }
kb-language = Change language
kb-notifications = Notifications
kb-premium = Premium / Subscription
kb-profile = My profile
kb-set-goal = 🎯 Set goal
kb-stat-day = Day
kb-stat-month = 30 Days
kb-stat-week = 7 Days
kb-weight-100 = ⚖️ 100g
kb-weight-200 = ⚖️ 200g
kb-weight-300 = ⚖️ 300g
kb-weight-50 = ⚖️ 50g
kb-weight-custom = ✍️ Enter other weight
kb-weight-pack = ⚖️ { $weight }g (Pack)

meal-deleted-completely = 🚫 All products deleted. Meal cancelled.
meal-item-detailed = 🍽 <b>{ $name }</b> ({ $weight }г)
    🔥 { $cal } kcal
    🥩 { $prot }g | 🧈 { $fat }g
    🥨 Carbs (Net): { $carb }g
    🌿 Fiber: { $fiber }g{ $alcohol_str }
meal-item-row-short = • { $name } ({ $weight }g) — { $cal } kcal
meal-saved = ✅ <b>{ $prefix } recorded in diary:</b>
meal-saved-multi = ✅ <b>Added to diary:</b>
meal-saved-single = ✅ <b>Entry added:</b>
meal-updated = 🔄 <b>Meal updated:</b>
meal-updated-multi = ✏️ <b>Diary updated:</b>
meal-updated-single = ✏️ <b>Entry updated:</b>

menu-add-food = Add food
menu-dashboard = Daily Dashboard
menu-mentor = Mentor / Tips
menu-settings = Settings
menu-weight = Weight

premium-promo = 💎 <b>OptiFood Premium</b>
    
    Remove all limits and get the most:
    • Unlimited photo recognition
    • Unlimited voice messages
    • Priority support

profile-prompt = 👤 Your profile settings:
prompt-add-food = 🍏 Send me a photo of the label or just write/say what you ate.

quota-exceeded = ❌ Limit exceeded. You used { $limit } of { $limit } attempts for this type of message.
    💳 Upgrade to Premium to remove limits.

save-error = ❌ Failed to save data. Try again.
save-success-detailed = ✅ <b>Recorded!</b>
    🍏 <b>{ $name }</b> ({ $weight }g)
    🔥 { $cal } kcal | 🥩 { $prot }г | 🧈 { $fat }г | 🍞 { $carb }г
save-success-short = ✅ Recorded: <b>{ $name }</b> ({ $weight }g)

settings-error = ❌ An error occurred. Try pressing /start first.
settings-invalid-goal = ❌ Please enter a realistic calorie goal (from 500 to 20000).
settings-menu-text = ⚙️ <b>Settings</b>
    Choose a section to manage your profile and bot parameters:
settings-profile = 🎯 <b>Goal Settings</b>
    Enter your daily calorie goal (e.g., 2000):
settings-success = ✅ Your daily goal is successfully set: <b>{ $goal } kcal</b>!

start-goal-suggestion = ⚙️ For accurate stats, let's set your daily calorie goal right away:
start-welcome = 👋 <b>Hello! I'm your OptiFood AI assistant.</b>
    🍏 Send me a photo of a label or just write what you ate.
    📊 Press /history to see your stats for today.
start-welcome-back = <b>Welcome back!</b> I'm ready to record your meals. Send me text, photo, or voice message.
start-welcome-new = 👋 <b>Hello! I'm OptiFood AI.</b> Let's set up your goals. Use the /profile command.

stats-title-day = 📊 Statistics ({ $date })
stats-title-month = 📊 30-day average ({ $date })
stats-title-week = 📊 7-day average ({ $date })

status-analyzing-photo = 🔍 <b>Analyzing photo...</b> (may take up to 15 seconds)
status-analyzing-text = 🧠 <b>Analyzing your entry...</b>
status-listening-voice = 🎧 <b>Listening to message...</b>

total-per-meal-detailed = 📊 <b>Total for meal: { $cals } kcal</b>
    🥩 Protein: { $prot }g | 🧈 Fat: { $fat }g
    🥨 Carbs (Net): { $carb }g
    🌿 Fiber: { $fiber }g{ $alcohol_str }

voice-transcribed = 🗣 <b>You said:</b> <i>«{ $text }»</i>

weight-invalid = ❌ Enter a correct number.
weight-prompt = ✍️ <b>Enter weight in grams (e.g., 150):</b>
mentor-analyzing = 🧠 Analyzing your day. Waiting for the diagnosis...
mentor-error = ❌ The mentor is temporarily unavailable or failed to analyze the data. Try again later.

mentor-result = 
    🧠 <b>VERDICT:</b> { $verdict }
    
    🧊 <b>THE COLD TRUTH:</b> { $cold_truth }
    
    ⚡ <b>NEXT STEP:</b> { $next_step }
error-access_denied = ❌ You don't have access to this record
error-item_not_found = ❌ Record not found
error-meal_not_found = ❌ Meal not found
error-user_not_found = ❌ User not found
meal-deleted = Meal deleted successfully
weight-updated = Weight updated successfully