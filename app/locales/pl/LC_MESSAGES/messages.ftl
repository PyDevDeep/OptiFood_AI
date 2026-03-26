admin-err-bot-premium = ❌ Nie można przyznać premium botowi.
admin-err-format-manual = ❌ Format: /give_premium [ID lub @username] [dni]
admin-err-format-reply = ❌ Format w odpowiedzi: /give_premium [dni]
admin-err-invalid-days = ❌ Liczba dni musi być liczbą całkowitą.
admin-err-invalid-id = ❌ Nieprawidłowy identyfikator.
admin-err-no-user = ❌ Nie można określić użytkownika.
admin-err-user-not-found = ❌ Nie znaleziono użytkownika w bazie.
admin-success-premium = ✅ Użytkownik { $ident_str } otrzymał premium do { $date }.

barcode-found = 🍏 <b>{ $name }</b> ({ $brand })
    📊 <b>Na 100g:</b>
    🔥 { $cal } kcal | 🥩 { $prot }g | 🧈 { $fat }g | 🍞 { $carb }g
    👇 <b>Wybierz wagę, którą zjadłeś:</b>

cancel-no-active = 🤷‍♂️ Brak aktywnych procesów do anulowania.
cancel-success = 🚫 <b>Działanie anulowane.</b>

correct-product-prompt = ✏️ <b>Wpisz poprawną nazwę produktu</b>
    Poszukam go w bazie lub zapytam AI. Waga porcji pozostanie bez zmian.
correct-product-text-only = ✏️ Proszę wpisać nazwę produktu tekstem.

daily-log-header = 🍽 Dzisiejsze wpisy:
data-lost = ⚠️ Część danych mogła zostać utracona z powodu błędu technicznego.

edit-error = ❌ Nie udało się zaktualizować.
edit-not-found = ❌ Nie znaleziono wpisu do edycji.
edit-success = ✅ Zaktualizowano: <b>{ $name }</b> waży teraz { $weight }g
edit-weight-prompt = ✍️ <b>Wpisz nową wagę (gramy):</b>

error-barcode-not-found = 🔍 Kod kreskowy <code>{ $barcode }</code> nie znaleziony.
error-data-integrity = ❌ Błąd integralności danych.
error-internal-error = ⚙️ Wystąpił błąd techniczny. Pracujemy nad rozwiązaniem.
error-item-not-found = ❌ Wpis nie znaleziony lub już usunięty.
error-no-items = ❌ W zapytaniu nie znaleziono żadnych produktów.
error-recognition-failed = ❌ Nie udało się rozpoznać jedzenia. Spróbuj opisać je inaczej.
error-replace-failed = ❌ Nie udało się zastąpić wpisu.
error-timeout = ⏳ System przeciążony. Spróbuj ponownie za minutę.
error-unknown = ❌ Wystąpił nieznany błąd.
error-vision-failed = 🤷‍♂️ AI nie rozpoznało jedzenia na zdjęciu.
error-voice-too-long = ⚠️ Wiadomość głosowa jest zbyt długa.

fallback-brand-ai = 🤖 Sztuczna inteligencja
fallback-unknown-product = ❓ Nieznany produkt

history-no-meals = 🍽 <b>Dzisiaj jeszcze nic nie zapisałeś.</b>
    Wyślij mi opis posiłku lub zdjęcie!
history-stats =
    { $title }
    
    🔥 Kalorie: { $total_cal } / { $goal } kcal
    📈 Postęp: [{ $progress }] { $percent }%
    
    🥩 Białko: { $total_prot }g
    🧈 Tłuszcze: { $total_fat }g
    🍞 Węglowodany (Netto): { $net_carb }g
       └ Błonnik: { $fiber }g (uwzględniono 🌿)
    
    🍷 Alkohol: { $alcohol } kcal
    (wymienione osobno, nie wlicza się do makroskładników)
history-user-not-found = ❌ Nie znaleziono Cię w bazie. Naciśnij /start.

item-deleted = 🗑 Produkt usunięty.

kb-back = ⬅️ Wstecz
kb-back-to-stats = ⬅️ Powrót do statystyk
kb-buy-premium = 💎 Kup Premium
kb-cancel = ❌ Anuluj
kb-correct-product = ✏️ Błędna nazwa: { $name }
kb-correct-products = 🔄 Popraw produkt
kb-correct-products-change = 🔄 Zmień
kb-delete-item = 🗑 Usuń
kb-edit-records = Edytuj wpisy
kb-edit-weight = ✏️ Waga: { $name }
kb-language = Zmień język
kb-notifications = Powiadomienia
kb-premium = Premium / Subskrypcja
kb-profile = Mój profil
kb-set-goal = 🎯 Ustaw cel
kb-stat-day = Dzień
kb-stat-month = 30 Dni
kb-stat-week = 7 Dni
kb-weight-100 = ⚖️ 100g
kb-weight-200 = ⚖️ 200g
kb-weight-300 = ⚖️ 300g
kb-weight-50 = ⚖️ 50g
kb-weight-custom = ✍️ Inna waga
kb-weight-pack = ⚖️ { $weight }g (Opakowanie)

meal-deleted-completely = 🚫 Wszystkie produkty usunięte. Posiłek anulowany.
meal-item-detailed = 🍽 <b>{ $name }</b> ({ $weight }g)
    🔥 { $cal } kcal
    🥩 { $prot }g | 🧈 { $fat }g
    🥨 Węglowodany (Netto): { $carb }g
    🌿 Błonnik: { $fiber }g{ $alcohol_str }
meal-item-row-short = • { $name } ({ $weight }g) — { $cal } kcal
meal-saved = ✅ <b>{ $prefix } zapisano w dzienniku:</b>
meal-saved-multi = ✅ <b>Dodano do dziennika:</b>
meal-saved-single = ✅ <b>Wpis dodany:</b>
meal-updated = 🔄 <b>Posiłek zaktualizowany:</b>
meal-updated-multi = ✏️ <b>Dziennik zaktualizowany:</b>
meal-updated-single = ✏️ <b>Wpis zaktualizowany:</b>

menu-add-food = Dodaj posiłek
menu-dashboard = Dashboard
menu-mentor = Mentor / Porady
menu-settings = Ustawienia
menu-weight = Waga

premium-promo = 💎 <b>OptiFood Premium</b>
    
    Zdejmij wszystkie limity:
    • Nielimitowane rozpoznawanie zdjęć
    • Nielimitowane wiadomości głosowe
    • Priorytetowe wsparcie

profile-prompt = 👤 Ustawienia profilu:
prompt-add-food = 🍏 Wyślij mi zdjęcie etykiety lub napisz/powiedz, co zjadłeś.

quota-exceeded = ❌ Limit wyczerpany ({ $limit }/{ $limit }).
    💳 Przejdź na Premium, aby zdjąć limity.

save-error = ❌ Nie udało się zapisać danych. Spróbuj ponownie.
save-success-detailed = ✅ <b>Zapisano!</b>
    🍏 <b>{ $name }</b> ({ $weight }g)
    🔥 { $cal } kcal | 🥩 { $prot }g | 🧈 { $fat }g | 🍞 { $carb }g
save-success-short = ✅ Zapisano: <b>{ $name }</b> ({ $weight }g)

settings-error = ❌ Błąd. Spróbuj najpierw naciśnąć /start.
settings-invalid-goal = ❌ Podaj realistyczną liczbę kalorii (500-20000).
settings-menu-text = ⚙️ <b>Ustawienia</b>
    Zarządzaj swoim profilem i parametrami bota:
settings-profile = 🎯 <b>Ustawienia celu</b>
    Wpisz swój dzienny cel kalorii (np. 2000):
settings-success = ✅ Cel został ustawiony: <b>{ $goal } kcal</b>!

start-goal-suggestion = ⚙️ Skonfigurujmy Twój dzienny cel kalorii:
start-welcome = 👋 <b>Cześć! Jestem Twoim asystentem OptiFood AI.</b>
    🍏 Wyślij mi zdjęcie etykiety lub napisz, co zjadłeś.
    📊 Naciśnij /history, aby zobaczyć statystyki.
start-welcome-back = <b>Witaj ponownie!</b> Jestem gotowy. Tekst, zdjęcie lub głos.
start-welcome-new = 👋 <b>Cześć! Jestem OptiFood AI.</b> Ustaw swoje cele przez /profile.

stats-title-day = 📊 Statystyki ({ $date })
stats-title-month = 📊 Średnia z 30 dni ({ $date })
stats-title-week = 📊 Średnia z 7 dni ({ $date })

status-analyzing-photo = 🔍 <b>Analizuję zdjęcie...</b> (może to zająć do 15s)
status-analyzing-text = 🧠 <b>Analizuję Twój wpis...</b>
status-listening-voice = 🎧 <b>Słucham wiadomości...</b>

total-per-meal-detailed = 📊 <b>Razem za posiłek: { $cals } kcal</b>
    🥩 Białko: { $prot }g | 🧈 Tłuszcze: { $fat }g
    🥨 Węglowodany (Netto): { $carb }g
    🌿 Błonnik: { $fiber }g{ $alcohol_str }

voice-transcribed = 🗣 <b>Powiedziałeś:</b> <i>«{ $text }»</i>

weight-invalid = ❌ Wpisz poprawną liczbę.
weight-prompt = ✍️ <b>Wpisz wagę w gramach (np. 150):</b>
mentor-analyzing = 🧠 Analizuję twój dzień. Czekam na diagnozę...
mentor-error = ❌ Mentor jest tymczasowo niedostępny lub nie mógł przeanalizować danych. Spróbuj ponownie później.

mentor-result = 
    🧠 <b>WERDYKT:</b> { $verdict }
    
    🧊 <b>GORZKA PRAWDA:</b> { $cold_truth }
    
    ⚡ <b>NASTĘPNY KROK:</b> { $next_step }
meal-deleted = Posiłek został pomyślnie usunięty
weight-updated = Waga została pomyślnie zaktualizowana
error-access_denied = ❌ Nie masz dostępu do tego rekordu
error-item_not_found = ❌ Nie znaleziono rekordu
error-meal_not_found = ❌ Nie znaleziono posiłku
error-user_not_found = ❌ Nie znaleziono użytkownika