## --- Sekcja: Powitanie i Onboarding ---

start-welcome = 👋 <b>Cześć! Jestem Twoim asystentem OptiFood AI.</b>
    
    🍏 Wyślij mi zdjęcie etykiety lub po prostu napisz, co zjadłeś.
    📊 Naciśnij /history, aby zobaczyć swoje dzisiejsze statystyki.

start-welcome-new = 👋 <b>Cześć! Jestem OptiFood AI.</b> Skonfigurujmy Twoje cele. Użyj komendy /profile.

start-welcome-back = <b>Witaj ponownie!</b> Jestem gotowy do zapisywania Twoich posiłków. Wyślij mi tekst, zdjęcie lub wiadomość głosową.

## --- Sekcja: Ustawienia profilu ---

settings-profile = 🎯 <b>Ustawienia celów</b>
    
    Wprowadź swoją dzienną normę kalorii (np. 2000):

settings-invalid-goal = ❌ Wprowadź poprawną liczbę kalorii (od 500 do 20000).

settings-success = ✅ Twoja dzienna norma została pomyślnie ustawiona: <b>{ $goal } kcal</b>!

settings-error = ❌ Wystąpił błąd. Spróbuj najpierw nacisnąć /start.

## --- Sekcja: Logowanie posiłków (Analiza i Zapis) ---

status-analyzing-photo = 🔍 <b>Analizuję zdjęcie...</b> (może to potrwać do 15 sekund)
status-analyzing-text = 🧠 <b>Analizuję Twój wpis...</b>
status-listening-voice = 🎧 <b>Słucham wiadomości...</b>

voice-transcribed = 🗣 <b>Powiedziałeś:</b> <i>"{ $text }"</i>

barcode-found = 🍏 <b>{ $name }</b> ({ $brand })
    
    📊 <b>Na 100g:</b>
    🔥 { $cal } kcal | 🥩 { $prot }g | 🧈 { $fat }g | 🍞 { $carb }g
    
    👇 <b>Wybierz wagę, którą zjadłeś:</b>

meal-saved = ✅ <b>{ $prefix } zapisano w dzienniku:</b>
total-per-meal = 📊 <b>Łącznie w posiłku:</b> { $cals } kcal | 🥩 { $prot }g | 🧈 { $fat }g | 🍞 { $carb }g

save-success-detailed = ✅ <b>Zapisano!</b>
    
    🍏 <b>{ $name }</b> ({ $weight }g)
    🔥 { $cal } kcal | 🥩 { $prot }g | 🧈 { $fat }g | 🍞 { $carb }g

save-success-short = ✅ Zapisano: <b>{ $name }</b> ({ $weight }g)

meal-item-row = 🍽 <b>{ $name }</b> ({ $weight }g)
    🔥 { $cal } kcal | 🥩 { $prot }g | 🧈 { $fat }g | 🍞 { $carb }g

meal-updated = 🔄 <b>Zaktualizowano posiłek:</b>

## --- Sekcja: Statystyki i Historia ---

history-user-not-found = ❌ Nie znalazłem Cię w bazie danych. Proszę naciśnij /start.

history-no-meals = 🍽 <b>Dzisiaj jeszcze nic nie zapisałeś.</b>
    Wyślij mi opis jedzenia lub zdjęcie!

history-stats = 📊 <b>Twoje statystyki na dziś ({ $date }):</b>
    
    🎯 <b>Postęp:</b> [{ $progress }] { $percent }%
    🔥 <b>Kalorie:</b> { $total_cal } / { $goal } kcal
    🍽 <b>Pozostało:</b> { $left_cal } kcal
    
    🥩 <b>Białka:</b> { $total_prot } g
    🧈 <b>Tłuszcze:</b> { $total_fat } g
    🍞 <b>Węglowodany:</b> { $total_carb } g

## --- Sekcja: Edycja i Akcje ---

weight-prompt = ✍️ <b>Wpisz wagę w gramach (np. 150):</b>
weight-invalid = ❌ Wprowadź poprawną liczbę.

edit-weight-prompt = ✍️ <b>Wprowadź nową wagę (gramy):</b>
edit-not-found = ❌ Nie udało się znaleźć wpisu do edycji.
edit-success = ✅ Zaktualizowano: <b>{ $name }</b> to teraz { $weight }g
edit-error = ❌ Nie udało się zaktualizować.

correct-product-prompt = ✏️ <b>Wprowadź poprawną nazwę produktu</b>
    Znajdę go w bazie danych lub zapytam AI. Waga porcji pozostanie bez zmian.

correct-product-text-only = ✏️ Proszę wprowadzić nazwę produktu tekstem.

cancel-no-active = 🤷‍♂️ Brak aktywnych procesów do anulowania.
cancel-success = 🚫 <b>Działanie anulowane.</b>

item-deleted = 🗑 Produkt usunięty.
meal-deleted-completely = 🚫 Wszystkie produkty usunięte. Posiłek anulowany.

## --- Sekcja: Błędy ---

error-recognition-failed = ❌ Nie udało się rozpoznać jedzenia. Spróbuj opisać je inaczej.
error-vision-failed = 🤷‍♂️ AI nie rozpoznało jedzenia na tym zdjęciu. Spróbuj zrobić wyraźniejsze zdjęcie lub wpisz tekst.
error-barcode-not-found = 🔍 Nie znaleziono kodu kreskowego <code>{ $barcode }</code>.
error-no-items = ❌ W Twoim zapytaniu nie znaleziono żadnych produktów.
error-timeout = ⏳ System jest przeciążony. Spróbuj ponownie za minutę.
error-voice-too-long = ⚠️ Wiadomość głosowa jest zbyt długa.
error-data-integrity = ❌ Błąd spójności danych. Skontaktuj się ze wsparciem.
error-internal = ⚙️ Wystąpił błąd techniczny. Pracujemy nad rozwiązaniem.
error-unknown = ❌ Wystąpił nieznany błąd.
error-internal-error = ⚙️ Błąd wewnętrzny.

## --- Sekcja: Klawiatury ---

kb-weight-pack = ⚖️ { $weight }g (Opakowanie)
kb-weight-custom = ✍️ Inna waga
kb-edit-weight = ✏️ Waga: { $name }
kb-weight-50 = ⚖️ 50g
kb-weight-100 = ⚖️ 100g
kb-weight-200 = ⚖️ 200g
kb-weight-300 = ⚖️ 300g
kb-cancel = ❌ Anuluj
kb-back = ⬅️ Wstecz
kb-delete-item = 🗑 Usuń
kb-correct-product = ✏️ Błędna nazwa: { $name }
kb-correct-products-change = 🔄 Zmień

## --- Sekcja: Fallbacki ---

fallback-brand-ai = 🤖 Sztuczna Inteligencja
fallback-unknown-product = ❓ Nieznany produkt

## --- Section: Subscriptions --
quota-exceeded = ❌ Osiągnięto limit ({ $limit }/{ $limit }). Kup Premium.
kb-buy-premium = 💎 Kup Premium

## --- Section: User Profile ---
profile-prompt = 👤 Ustawienia Twojego profilu:
save-error = ❌ Nie udało się zapisać danych.
data-lost = ⚠️ Możliwa utrata danych (błąd techniczny).

## --- Section: Admin ---
admin-err-no-user = ❌ Nie rozpoznano użytkownika.
admin-err-bot-premium = ❌ Nie można dać premium botowi.
admin-err-format-reply = ❌ Format: /give_premium [dni]
admin-err-format-manual = ❌ Format: /give_premium [ID] [dni]
admin-err-invalid-id = ❌ Nieprawidłowy identyfikator.
admin-err-invalid-days = ❌ Nieprawidłowa liczba dni.
admin-err-user-not-found = ❌ Nie znaleziono użytkownika.
prompt-add-food = 🍏 Wyślij mi zdjęcie etykiety lub po prostu powiedz/napisz, co zjadłeś.

settings-menu-text = ⚙️ <b>Ustawienia</b>
        Wybierz sekcję, aby zarządzać swoim profilem i параметrami bota:

kb-notifications = Powiadomienia

kb-language = Zmień język

kb-profile = Mój profil

kb-premium = Premium / Subskrypcja

menu-add-food = Dodaj jedzenie

menu-mentor = Mentor / Porady

menu-weight = Waga

kb-edit-records = Edytuj wpisy

menu-dashboard = Panel dzienny

menu-settings = Ustawienia

total-per-meal-detailed = 📊 <b>Razem za posiłek: { $cals } kcal</b>
        
        🥩 Białko: { $prot }g | 🧈 Tłuszcze: { $fat }g
        🥨 Węglowodany (Netto): { $carb }g
        🌿 Błonnik: { $fiber }g
        { $alcohol -> [0] {""} *[other] 🍷 Alkohol: { $alcohol } kcal (puste kalorie) }

meal-item-row-short = • { $name } ({ $weight }g) — { $cal } kcal

meal-saved-multi = ✅ <b>Dodano do dziennika:</b>

meal-item-detailed = 🍽 <b>{ $name }</b> ({ $weight }g)
        🔥 { $cal } kcal
        🥩 { $prot }g | 🧈 { $fat }g
        🥨 Węglowodany (Netto): { $carb }g
        🌿 Błonnik: { $fiber }g
        { $alcohol -> [0] {""} *[other] 🍷 Alkohol: { $alcohol } kcal }

meal-saved-single = ✅ <b>Wpis dodany:</b>

kb-correct-products = Popraw produkty

admin-success-premium = ✅ Premium zostało pomyślnie aktywowane

error-replace-failed = ❌ Nie udało się zamienić wpisu
kb-edit-records = Edytuj wpisy
kb-back-to-stats = ⬅️ Powrót do statystyk
daily-log-header = 🍽 Dzisiejsze wpisy:
error-item-not-found = ❌ Wpis nie znaleziony lub już usunięty.
item-deleted = 🗑 Wpis usunięty.
premium-promo = ⭐️ Przejdź na Premium!

history-stats = 📊 Statystyki ({ $date })
    
    🔥 Kalorie: { $total_cal } / { $goal } kcal
    [{ $progress }] { $percent }%
    
    🥩 Białko: { $total_prot }g
    🧈 Tłuszcze: { $total_fat }g
    🍞 Węglowodany (Netto): { $net_carb }g
       └ Błonnik: { $fiber }g (już odliczone 🌿)
    
    🍷 Alkohol: { $alcohol } kcal
    (śledzony osobno, poza makrami)