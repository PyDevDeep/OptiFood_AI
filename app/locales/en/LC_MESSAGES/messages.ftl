## --- Section: Greeting and Onboarding ---

start-welcome = 👋 <b>Hi! I'm your OptiFood AI assistant.</b>
    🍏 Send me a photo of a label or just type what you've eaten.
    📊 Press /history to see your stats for today.

start-welcome-new = 👋 <b>Hi! I'm OptiFood AI.</b> Let's set up your goals. Use the /profile command.

start-welcome-back = <b>Welcome back!</b> I'm ready to log your meals. Send me text, a photo, or a voice message.

## --- Section: Profile Settings ---

settings-profile = 🎯 <b>Goal Settings</b>
    Enter your daily calorie goal (e.g., 2000):

settings-invalid-goal = ❌ Please enter a realistic number of calories (from 500 to 20,000).

settings-success = ✅ Your daily goal has been set to: <b>{ $goal } kcal</b>!

settings-error = ❌ An error occurred. Please try pressing /start first.

## --- Section: Food Logging (Analysis and Saving) ---

status-analyzing-photo = 🔍 <b>Analyzing photo...</b> (this may take up to 15 seconds)
status-analyzing-text = 🧠 <b>Analyzing your entry...</b>
status-listening-voice = 🎧 <b>Listening to message...</b>

voice-transcribed = 🗣 <b>You said:</b> <i>“{ $text }”</i>

barcode-found = 🍏 <b>{ $name }</b> ({ $brand })
    📊 <b>Per 100g:</b>
    🔥 { $cal } kcal | 🥩 { $prot }g | 🧈 { $fat }g | 🍞 { $carb }g
    👇 <b>Select the weight you consumed:</b>

meal-saved = ✅ <b>{ $prefix } logged to diary:</b>

save-success-detailed = ✅ <b>Logged!</b>
    🍏 <b>{ $name }</b> ({ $weight }g)
    🔥 { $cal } kcal | 🥩 { $prot }g | 🧈 { $fat }g | 🍞 { $carb }g

save-success-short = ✅ Logged: <b>{ $name }</b> ({ $weight }g)

meal-updated = 🔄 <b>Meal updated:</b>

meal-item-detailed = 🍽 <b>{ $name }</b> ({ $weight }g)
    🔥 { $cal } kcal
    🥩 Protein: { $prot }g | 🧈 Fat: { $fat }g
    🥨 Net Carbs: { $carb }g
    🌿 Fiber: { $fiber }g{ $alcohol_str }

meal-saved-single = ✅ <b>Entry added:</b>

meal-saved-multi = ✅ <b>Added to diary:</b>

total-per-meal-detailed = 📊 <b>Meal total: { $cals } kcal</b>
    🥩 Protein: { $prot }g | 🧈 Fat: { $fat }g
    🥨 Net Carbs: { $carb }g
    🌿 Fiber: { $fiber }g{ $alcohol_str }

meal-item-row-short = • { $name } ({ $weight }g) — { $cal } kcal

meal-updated-single = ✏️ <b>Entry updated:</b>
meal-updated-multi = ✏️ <b>Diary updated:</b>

## --- Section: Stats and History ---

history-user-not-found = ❌ I couldn't find you in the database. Please press /start.

history-no-meals = 🍽 <b>You haven't logged anything today.</b>
    Send me a food description or a photo!

history-stats = 📊 <b>Your stats for today ({ $date }):</b>
    🎯 <b>Progress:</b> [{ $progress }] { $percent }%
    🔥 <b>Calories:</b> { $total_cal } / { $goal } kcal
    🍽 <b>Remaining:</b> { $left_cal } kcal
    🥩 <b>Protein:</b> { $total_prot } g
    🧈 <b>Fat:</b> { $total_fat } g
    🍞 <b>Carbs:</b> { $total_carb } g

## --- Section: Editing and Actions ---

weight-prompt = ✍️ <b>Enter weight in grams (e.g., 150):</b>
weight-invalid = ❌ Please enter a valid number.

edit-weight-prompt = ✍️ <b>Enter new weight (grams):</b>
edit-not-found = ❌ Could not find the entry to edit.
edit-success = ✅ Updated: <b>{ $name }</b> is now { $weight }g
edit-error = ❌ Update failed.

correct-product-prompt = ✏️ <b>Enter the correct product name</b>
    I will find it in the database or ask the AI. The portion weight will remain the same.

correct-product-text-only = ✏️ Please enter the product name as text.

cancel-no-active = 🤷‍♂️ No active processes to cancel.
cancel-success = 🚫 <b>Action cancelled.</b>

item-deleted = 🗑 Product deleted.
meal-deleted-completely = 🚫 All products removed. Meal entry cancelled.

## --- Section: Errors ---

error-recognition-failed = ❌ Failed to recognize the food. Try describing it differently.
error-vision-failed = 🤷‍♂️ AI couldn't recognize the food in the photo. Take a clearer shot or type it in.
error-barcode-not-found = 🔍 Barcode <code>{ $barcode }</code> not found.
error-no-items = ❌ No food items found in the request.
error-timeout = ⏳ System is overloaded. Try again in a minute.
error-voice-too-long = ⚠️ Voice message is too long.
error-data-integrity = ❌ Data integrity error.
error-internal-error = ⚙️ A technical error occurred. We are already working on a fix.
error-unknown = ❌ An unknown error occurred.
error-replace-failed = ❌ Failed to replace the entry.

## --- Section: Keyboards ---

kb-weight-pack = ⚖️ { $weight }g (Package)
kb-weight-custom = ✍️ Enter other weight
kb-edit-weight = ✏️ Weight: { $name }
kb-weight-50 = ⚖️ 50g
kb-weight-100 = ⚖️ 100g
kb-weight-200 = ⚖️ 200g
kb-weight-300 = ⚖️ 300g
kb-cancel = ❌ Cancel
kb-back = ⬅️ Back
kb-delete-item = 🗑 Delete
kb-correct-product = ✏️ Wrong name: { $name }
kb-correct-products-change = 🔄 Change
kb-correct-products = 🔄 Correct Product

## --- Section: Fallbacks ---

fallback-brand-ai = 🤖 Artificial Intelligence
fallback-unknown-product = ❓ Unknown Product

## --- Section: Admin ---

admin-err-no-user = ❌ Unable to determine user from this message.
admin-err-bot-premium = ❌ Cannot grant premium to a bot.
admin-err-format-reply = ❌ Reply format: /give_premium [days]
admin-err-format-manual = ❌ Format: /give_premium [ID or @username] [days]
admin-err-invalid-id = ❌ Invalid identifier.
admin-err-invalid-days = ❌ Number of days must be an integer.
admin-success-premium = ✅ User { $ident_str } granted premium until { $date }.
admin-err-user-not-found = ❌ User not found in database.

## --- Section: Subscriptions ---

quota-exceeded = ❌ Limit reached. You've used { $limit } of { $limit } attempts for this message type.
    💳 Upgrade to Premium to remove limits.
kb-buy-premium = 💎 Get Premium

## --- Section: User Profile ---

profile-prompt = 👤 Your profile settings:
save-error = ❌ Failed to save data. Try again.
data-lost = ⚠️ Some data might have been lost due to a technical glitch.
prompt-add-food = 🍏 Send me a photo of a label or just type/say what you've eaten.

settings-menu-text = ⚙️ <b>Settings</b>
    Choose a section to manage your profile and bot parameters:

kb-notifications = Notifications
kb-language = Change Language
kb-profile = My Profile
kb-premium = Premium / Subscription

menu-add-food = Add Food
menu-mentor = Mentor / Tips
menu-weight = Weight
kb-edit-records = Edit Entries
menu-dashboard = Daily Dashboard
menu-settings = Settings
premium-promo = 💎 <b>OptiFood Premium</b>
    
    Remove all limits and get the most out of it:
    • Unlimited photo recognition
    • Unlimited voice messages
    • Priority support
kb-edit-records = Edit records
kb-back-to-stats = ⬅️ Back to stats
daily-log-header = 🍽 Today's records:

error-item-not-found = ❌ Record not found or already deleted.
item-deleted = 🗑 Record deleted.

kb-stat-day = Day
kb-stat-week = 7 Days
kb-stat-month = 30 Days

stats-title-day = 📊 Statistics ({ $date })
stats-title-week = 📊 7-Day Average ({ $date })
stats-title-month = 📊 30-Day Average ({ $date })

history-stats =
    { $title }
    
    🔥 Calories: { $total_cal } / { $goal } kcal
    📈 Progress: [{ $progress }] { $percent }%
    
    🥩 Protein: { $total_prot }g
    🧈 Fat: { $total_fat }g
    🍞 Carbs (Net): { $net_carb }g
       └ Fiber: { $fiber }g (already deducted 🌿)
    
    🍷 Alcohol: { $alcohol } kcal
    (tracked separately, not in macros)