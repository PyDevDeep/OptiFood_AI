## --- Section: Welcome & Onboarding ---

start-welcome = 👋 <b>Hi! I'm your OptiFood AI assistant.</b>
    
    🍏 Send me a photo of a food label or just write what you ate.
    📊 Press /history to view your stats for today.

start-welcome-new = 👋 <b>Hi! I'm OptiFood AI.</b> Let's set up your goals. Use the /profile command.

start-welcome-back = <b>Welcome back!</b> I'm ready to log your meals. Send me a text, photo, or voice message.

## --- Section: Profile Settings ---

settings-profile = 🎯 <b>Goal Settings</b>
    
    Enter your daily calorie goal (e.g.: 2000):

settings-invalid-goal = ❌ Please enter a valid calorie number (from 500 to 20000).

settings-success = ✅ Your daily goal has been successfully set to: <b>{ $goal } kcal</b>!

settings-error = ❌ An error occurred. Please try pressing /start first.

## --- Section: Food Logging (Analysis & Saving) ---

status-analyzing-photo = 🔍 <b>Analyzing photo...</b> (up to 15 seconds)
status-analyzing-text = 🧠 <b>Analyzing your log...</b>
status-listening-voice = 🎧 <b>Listening to the voice message...</b>

voice-transcribed = 🗣 <b>You said:</b> <i>"{ $text }"</i>

barcode-found = 🍏 <b>{ $name }</b> ({ $brand })
    
    📊 <b>Per 100g:</b>
    🔥 { $cal } kcal | 🥩 { $prot }g | 🧈 { $fat }g | 🍞 { $carb }g
    
    👇 <b>Select the weight you ate:</b>

meal-saved = ✅ <b>{ $prefix } saved to diary:</b>
total-per-meal = 📊 <b>Meal total:</b> { $cals } kcal | 🥩 { $prot }g | 🧈 { $fat }g | 🍞 { $carb }g

save-success-detailed = ✅ <b>Saved!</b>
    
    🍏 <b>{ $name }</b> ({ $weight }g)
    🔥 { $cal } kcal | 🥩 { $prot }g | 🧈 { $fat }g | 🍞 { $carb }g

save-success-short = ✅ Saved: <b>{ $name }</b> ({ $weight }g)

meal-item-row = 🍽 <b>{ $name }</b> ({ $weight }g)
    🔥 { $cal } kcal | 🥩 { $prot }g | 🧈 { $fat }g | 🍞 { $carb }g

meal-updated = 🔄 <b>Meal updated:</b>

## --- Section: Stats & History ---

history-user-not-found = ❌ I couldn't find you in the database. Please press /start.

history-no-meals = 🍽 <b>You haven't logged anything today yet.</b>
    Send me a food description or a photo!

history-stats = 📊 <b>Your stats for today ({ $date }):</b>
    
    🎯 <b>Progress:</b> [{ $progress }] { $percent }%
    🔥 <b>Calories:</b> { $total_cal } / { $goal } kcal
    🍽 <b>Remaining:</b> { $left_cal } kcal
    
    🥩 <b>Proteins:</b> { $total_prot } g
    🧈 <b>Fats:</b> { $total_fat } g
    🍞 <b>Carbs:</b> { $total_carb } g

## --- Section: Editing & Actions ---

weight-prompt = ✍️ <b>Enter weight in grams (e.g., 150):</b>
weight-invalid = ❌ Please enter a valid number.

edit-weight-prompt = ✍️ <b>Enter new weight (grams):</b>
edit-not-found = ❌ Could not find the record to edit.
edit-success = ✅ Updated: <b>{ $name }</b> is now { $weight }g
edit-error = ❌ Failed to update.

correct-product-prompt = ✏️ <b>Enter the correct product name</b>
    I'll find it in the database or ask AI. The portion weight will remain the same.

correct-product-text-only = ✏️ Please enter the product name as text.

cancel-no-active = 🤷‍♂️ No active processes to cancel.
cancel-success = 🚫 <b>Action canceled.</b>

item-deleted = 🗑 Product deleted.
meal-deleted-completely = 🚫 All items deleted. Meal log canceled.

## --- Section: Errors ---

error-recognition-failed = ❌ Could not recognize the food. Try describing it differently.
error-vision-failed = 🤷‍♂️ AI couldn't recognize food on this photo. Try a clearer shot or use text.
error-barcode-not-found = 🔍 Barcode <code>{ $barcode }</code> not found.
error-no-items = ❌ No products found in your request.
error-timeout = ⏳ System overloaded. Please try again in a minute.
error-voice-too-long = ⚠️ Voice message is too long.
error-data-integrity = ❌ Data integrity error. Please contact support.
error-internal-error = ⚙️ Technical error occurred. We are already working on a fix.
error-unknown = ❌ An unknown error occurred.
error-vision_recognition-failed = ❌ Failed to recognize food from the image. Please try a clearer photo.
## --- Section: Keyboards ---

kb-weight-pack = ⚖️ { $weight }g (Package)
kb-weight-custom = ✍️ Custom weight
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

fallback-brand-ai = 🤖 AI
fallback-unknown-product = ❓ Unknown product

## --- Section: Subscriptions ---
quota-exceeded = ❌ Limit reached. You've used { $limit } of { $limit } attempts for this content type.
    
    💳 Upgrade to Premium to remove limits.
kb-buy-premium = 💎 Buy Premium

## --- Section: User Profile ---
profile-prompt = 👤 Your Profile Settings:
save-error = ❌ Failed to save data. Please try again.
data-lost = ⚠️ Some data might have been lost due to a technical glitch.

## --- Section: Admin Errors ---
admin-err-no-user = ❌ Could not determine user from this message.
admin-err-bot-premium = ❌ Cannot give premium to a bot.
admin-err-format-reply = ❌ Format for reply: /give_premium [days]
admin-err-format-manual = ❌ Format: /give_premium [ID or @username] [days]
admin-err-invalid-id = ❌ Invalid identifier.
admin-err-invalid-days = ❌ Days must be an integer.
admin-err-user-not-found = ❌ User not found in database.
admin-success-premium = ✅ User { $ident_str } has been given premium until { $date }.
prompt-add-food = 🍏 Send me a photo of the label or just tell/type what you ate.

settings-menu-text = ⚙️ <b>Settings</b>
        Select a section to manage your profile and bot parameters:

kb-notifications = Notifications

kb-language = Change Language

kb-profile = My Profile

kb-premium = Premium / Subscription

menu-add-food = Add food

menu-mentor = Mentor / Tips

menu-weight = Weight

kb-edit-records = Edit records

menu-dashboard = Daily Dashboard

menu-settings = Settings

total-per-meal-detailed = 📊 <b>Meal total: { $cals } kcal</b>
        
        🥩 Protein: { $prot }g | 🧈 Fat: { $fat }g
        🥨 Carbs (Net): { $carb }g
        🌿 Fiber: { $fiber }g
        { $alcohol -> [0] {""} *[other] 🍷 Alcohol: { $alcohol } kcal (empty calories) }

meal-item-row-short = • { $name } ({ $weight }g) — { $cal } kcal

meal-saved-multi = ✅ <b>Added to diary:</b>

meal-item-detailed = 🍽 <b>{ $name }</b> ({ $weight }g)
        🔥 { $cal } kcal
        🥩 { $prot }g | 🧈 { $fat }g
        🥨 Carbs (Net): { $carb }g
        🌿 Fiber: { $fiber }g
        { $alcohol -> [0] {""} *[other] 🍷 Alcohol: { $alcohol } kcal }

meal-saved-single = ✅ <b>Record added:</b>

error-replace-failed = ❌ Failed to replace record
