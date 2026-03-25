## --- Section: Welcome & Onboarding ---

start-welcome = 👋 <b>Hi! I am your OptiFood AI assistant.</b>
    🍏 Send me a photo of a food label or just type what you ate.
    📊 Press /history to see your statistics for today.

start-welcome-new = 👋 <b>Hi! I am OptiFood AI.</b> Let's set up your goals. Use the /profile command.

start-welcome-back = <b>Welcome back!</b> I’m ready to log your meals. Send me text, a photo, or a voice message.

## --- Section: Profile Settings ---

settings-profile = 🎯 <b>Goal Settings</b>
    Enter your daily calorie limit (e.g., 2000):

settings-invalid-goal = ❌ Please enter a realistic calorie number (from 500 to 20000).

settings-success = ✅ Your daily goal has been successfully set: <b>{ $goal } kcal</b>!

settings-error = ❌ An error occurred. Try pressing /start first.

## --- Section: Food Logging (Analysis & Saving) ---

status-analyzing-photo = 🔍 <b>Analyzing photo...</b> (this may take up to 15 seconds)
status-analyzing-text = 🧠 <b>Analyzing your entry...</b>
status-listening-voice = 🎧 <b>Listening to message...</b>

voice-transcribed = 🗣 <b>You said:</b> <i>«{ $text }»</i>

barcode-found = 🍏 <b>{ $name }</b> ({ $brand })
    📊 <b>Per 100g:</b>
    🔥 { $cal } kcal | 🥩 { $prot }g | 🧈 { $fat }g | 🍞 { $carb }g
    👇 <b>Choose the weight you ate:</b>

meal-saved = ✅ <b>{ $prefix } logged in diary:</b>

save-success-detailed = ✅ <b>Logged!</b>
    🍏 <b>{ $name }</b> ({ $weight }g)
    🔥 { $cal } kcal | 🥩 { $prot }g | 🧈 { $fat }g | 🍞 { $carb }g

save-success-short = ✅ Logged: <b>{ $name }</b> ({ $weight }g)

meal-updated = 🔄 <b>Meal updated:</b>

meal-item-detailed = 🍽 <b>{ $name }</b> ({ $weight }g)
    🔥 { $cal } kcal
    🥩 { $prot }g | 🧈 { $fat }g
    🥨 Carbs (Net): { $carb }g
    🌿 Fiber: { $fiber }g{ $alcohol_str }

meal-saved-single = ✅ <b>Record added:</b>

meal-saved-multi = ✅ <b>Added to diary:</b>

total-per-meal-detailed = 📊 <b>Meal total: { $cals } kcal</b>
    🥩 Protein: { $prot }g | 🧈 Fat: { $fat }g
    🥨 Carbs (Net): { $carb }g
    🌿 Fiber: { $fiber }g{ $alcohol_str }

meal-item-row-short = • { $name } ({ $weight }g) — { $cal } kcal

meal-updated-single = ✏️ <b>Record updated:</b>
meal-updated-multi = ✏️ <b>Diary updated:</b>

## --- Section: History & Stats ---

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

## --- Section: Editing & Actions ---

weight-prompt = ✍️ <b>Enter weight in grams (e.g., 150):</b>
weight-invalid = ❌ Please enter a valid number.

edit-weight-prompt = ✍️ <b>Enter new weight (grams):</b>
edit-not-found = ❌ Could not find record to edit.
edit-success = ✅ Updated: <b>{ $name }</b> is now { $weight }g
edit-error = ❌ Update failed.

correct-product-prompt = ✏️ <b>Enter the correct product name</b>
    I will search for it in the database or ask AI. Portion weight will remain unchanged.

correct-product-text-only = ✏️ Please enter the product name as text.

cancel-no-active = 🤷‍♂️ No active processes to cancel.
cancel-success = 🚫 <b>Action canceled.</b>

item-deleted = 🗑 Item deleted.
meal-deleted-completely = 🚫 All items deleted. Meal entry canceled.

## --- Section: Errors ---

error-recognition-failed = ❌ Failed to recognize food. Try describing it differently.
error-vision-failed = 🤷‍♂️ AI couldn't recognize the food in the photo. Take a clearer picture or type it as text.
error-barcode-not-found = 🔍 Barcode <code>{ $barcode }</code> not found.
error-no-items = ❌ No items found in the request.
error-timeout = ⏳ System overloaded. Try again in a minute.
error-voice-too-long = ⚠️ Voice message is too long.
error-data-integrity = ❌ Data integrity error.
error-internal-error = ⚙️ A technical error occurred. We are already working on a fix.
error-unknown = ❌ An unknown error occurred.
error-replace-failed = ❌ Failed to replace record.

## --- Section: Keyboards ---

kb-weight-pack = ⚖️ { $weight }g (Package)
kb-weight-custom = ✍️ Enter custom weight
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
kb-correct-products = 🔄 Correct product

## --- Section: Fallbacks ---

fallback-brand-ai = 🤖 Artificial Intelligence
fallback-unknown-product = ❓ Unknown product

## --- Section: Admin ---

admin-err-no-user = ❌ Unable to identify user from this message.
admin-err-bot-premium = ❌ Cannot give premium to a bot.
admin-err-format-reply = ❌ Format for reply: /give_premium [days]
admin-err-format-manual = ❌ Format: /give_premium [ID or @username] [days]
admin-err-invalid-id = ❌ Invalid identifier.
admin-err-invalid-days = ❌ Number of days must be an integer.
admin-success-premium = ✅ User { $ident_str } granted premium until { $date }.
admin-err-user-not-found = ❌ User not found in database.

## --- Section: Subscriptions ---

quota-exceeded = ❌ Limit reached. You have used { $limit } out of { $limit } attempts for this message type.
    💳 Upgrade to Premium to remove limits.
kb-buy-premium = 💎 Buy Premium

## --- Section: User Profile ---

profile-prompt = 👤 Your profile settings:
save-error = ❌ Failed to save data. Try again.
data-lost = ⚠️ Some data might have been lost due to a technical glitch.
prompt-add-food = 🍏 Send me a photo of a label or just type/say what you ate.

settings-menu-text = ⚙️ <b>Settings</b>
    Choose a section to manage your profile and bot parameters:

kb-notifications = Notifications
kb-language = Change Language
kb-profile = My Profile
kb-premium = Premium / Subscription

menu-add-food = Add Food
menu-mentor = Mentor / Tips
menu-weight = Weight
kb-edit-records = Edit Records
menu-dashboard = Daily Dashboard
menu-settings = Settings