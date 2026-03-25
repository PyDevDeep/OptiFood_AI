## --- Sektion: Willkommen & Onboarding ---

start-welcome = 👋 <b>Hallo! Ich bin dein OptiFood AI Assistent.</b>
    
    🍏 Schicke mir ein Foto vom Etikett oder schreibe mir, was du gegessen hast.
    📊 Drücke /history, um deine heutige Statistik zu sehen.

start-welcome-new = 👋 <b>Hallo! Ich bin OptiFood AI.</b> Lass uns deine Ziele festlegen. Nutze den Befehl /profile.

start-welcome-back = <b>Willkommen zurück!</b> Ich bin bereit, deine Mahlzeiten zu erfassen. Sende mir Text, Fotos oder Sprachnachrichten.

## --- Sektion: Profileinstellungen ---

settings-profile = 🎯 <b>Zieleinstellungen</b>
    
    Gib deinen täglichen Kalorienbedarf ein (z. B. 2000):

settings-invalid-goal = ❌ Bitte gib eine gültige Kalorienzahl ein (von 500 bis 20000).

settings-success = ✅ Dein Tagesziel wurde erfolgreich festgelegt: <b>{ $goal } kcal</b>!

settings-error = ❌ Ein Fehler ist aufgetreten. Bitte drücke zuerst /start.

## --- Sektion: Protokollierung (Analyse & Speichern) ---

status-analyzing-photo = 🔍 <b>Analysiere Foto...</b> (kann bis zu 15 Sekunden dauern)
status-analyzing-text = 🧠 <b>Analysiere deinen Eintrag...</b>
status-listening-voice = 🎧 <b>Höre Sprachnachricht ab...</b>

voice-transcribed = 🗣 <b>Du hast gesagt:</b> <i>„{ $text }“</i>

barcode-found = 🍏 <b>{ $name }</b> ({ $brand })
    
    📊 <b>Pro 100g:</b>
    🔥 { $cal } kcal | 🥩 { $prot }g | 🧈 { $fat }g | 🍞 { $carb }g
    
    👇 <b>Wähle das verzehrte Gewicht:</b>

meal-saved = ✅ <b>{ $prefix } im Tagebuch gespeichert:</b>
total-per-meal = 📊 <b>Mahlzeit Gesamt:</b> { $cals } kcal | 🥩 { $prot }g | 🧈 { $fat }g | 🍞 { $carb }g

save-success-detailed = ✅ <b>Gespeichert!</b>
    
    🍏 <b>{ $name }</b> ({ $weight }g)
    🔥 { $cal } kcal | 🥩 { $prot }g | 🧈 { $fat }g | 🍞 { $carb }g

save-success-short = ✅ Gespeichert: <b>{ $name }</b> ({ $weight }g)

meal-item-row = 🍽 <b>{ $name }</b> ({ $weight }g)
    🔥 { $cal } kcal | 🥩 { $prot }g | 🧈 { $fat }g | 🍞 { $carb }g

meal-updated = 🔄 <b>Mahlzeit aktualisiert:</b>

## --- Sektion: Statistik & Verlauf ---

history-user-not-found = ❌ Ich konnte dich nicht in der Datenbank finden. Bitte drücke /start.

history-no-meals = 🍽 <b>Du hast heute noch nichts eingetragen.</b>
    Sende mir eine Beschreibung deines Essens oder ein Foto!

history-stats = 📊 <b>Deine Statistik für heute ({ $date }):</b>
    
    🎯 <b>Fortschritt:</b> [{ $progress }] { $percent }%
    🔥 <b>Kalorien:</b> { $total_cal } / { $goal } kcal
    🍽 <b>Verbleibend:</b> { $left_cal } kcal
    
    🥩 <b>Eiweiß:</b> { $total_prot } g
    🧈 <b>Fett:</b> { $total_fat } g
    🍞 <b>Kohlenhydrate:</b> { $total_carb } g

## --- Sektion: Bearbeitung & Aktionen ---

weight-prompt = ✍️ <b>Gewicht in Gramm eingeben (z. B. 150):</b>
weight-invalid = ❌ Bitte gib eine gültige Zahl ein.

edit-weight-prompt = ✍️ <b>Neues Gewicht eingeben (Gramm):</b>
edit-not-found = ❌ Eintrag zum Bearbeiten nicht gefunden.
edit-success = ✅ Aktualisiert: <b>{ $name }</b> ist jetzt { $weight }g
edit-error = ❌ Aktualisierung fehlgeschlagen.

correct-product-prompt = ✏️ <b>Gib den richtigen Produktnamen ein</b>
    Ich suche in der Datenbank oder frage die KI. Das Gewicht bleibt unverändert.

correct-product-text-only = ✏️ Bitte gib den Produktnamen als Text ein.

cancel-no-active = 🤷‍♂️ Keine aktiven Prozesse zum Abbrechen.
cancel-success = 🚫 <b>Vorgang abgebrochen.</b>

item-deleted = 🗑 Produkt gelöscht.
meal-deleted-completely = 🚫 Alle Produkte gelöscht. Mahlzeit abgebrochen.

## --- Sektion: Fehler ---

error-recognition-failed = ❌ Essen konnte nicht erkannt werden. Versuche es anders zu beschreiben.
error-vision-failed = 🤷‍♂️ KI konnte das Essen auf dem Foto nicht erkennen. Versuche ein schärferes Bild oder Text.
error-barcode-not-found = 🔍 Barcode <code>{ $barcode }</code> nicht gefunden.
error-no-items = ❌ Keine Produkte in deiner Anfrage gefunden.
error-timeout = ⏳ System überlastet. Bitte versuche es in einer Minute erneut.
error-voice-too-long = ⚠️ Sprachnachricht ist zu lang.
error-data-integrity = ❌ Fehler bei der Datenintegrität. Bitte kontaktiere den Support.
error-internal = ⚙️ Ein technischer Fehler ist aufgetreten. Wir arbeiten bereits an einer Lösung.
error-unknown = ❌ Ein unbekannter Fehler ist aufgetreten.
error-internal-error = ⚙️ Interner Fehler.

## --- Sektion: Tastaturen ---

kb-weight-pack = ⚖️ { $weight }g (Packung)
kb-weight-custom = ✍️ Anderes Gewicht
kb-edit-weight = ✏️ Gewicht: { $name }
kb-weight-50 = ⚖️ 50g
kb-weight-100 = ⚖️ 100g
kb-weight-200 = ⚖️ 200g
kb-weight-300 = ⚖️ 300g
kb-cancel = ❌ Abbrechen
kb-back = ⬅️ Zurück
kb-delete-item = ❌ Löschen
kb-correct-product = ✏️ Name falsch: { $name }
kb-correct-products-change = 🔄 Ändern

## --- Sektion: Fallbacks ---

fallback-brand-ai = 🤖 Künstliche Intelligenz
fallback-unknown-product = ❓ Unbekanntes Produkt

## --- Section: Subscriptions --
quota-exceeded = ❌ Limit erreicht ({ $limit }/{ $limit }). Upgrade auf Premium.
kb-buy-premium = 💎 Premium kaufen

## --- Section: User Profile ---
profile-prompt = 👤 Ihre Profileinstellungen:
save-error = ❌ Fehler beim Speichern der Daten.
data-lost = ⚠️ Datenverlust durch technischen Fehler möglich.

## --- Section: Admin ---
admin-err-no-user = ❌ Benutzer nicht erkannt.
admin-err-bot-premium = ❌ Kein Premium für Bots.
admin-err-format-reply = ❌ Format: /give_premium [Tage]
admin-err-format-manual = ❌ Format: /give_premium [ID] [Tage]
admin-err-invalid-id = ❌ Ungültige ID.
admin-err-invalid-days = ❌ Ungültige Anzahl an Tagen.
admin-err-user-not-found = ❌ Benutzer nicht gefunden.
admin-success-premium = ✅ Benutzer { $ident_str } erhält Premium bis { $date }.
prompt-add-food = 🍏 Schicke mir ein Foto des Etiketts oder sage/schreibe einfach, was du gegessen hast.

settings-menu-text = ⚙️ <b>Einstellungen</b>
        Wählen Sie einen Bereich aus, um Ihr Profil und Ihre Bot-Parameter zu verwalten:

kb-notifications = Benachrichtigungen

kb-language = Sprache ändern

kb-profile = Mein Profil

kb-premium = Premium / Abo

menu-add-food = Essen hinzufügen

menu-mentor = Mentor / Tipps

menu-weight = Gewicht

kb-edit-records = Einträge bearbeiten

menu-dashboard = Tages-Dashboard

menu-settings = Einstellungen

total-per-meal-detailed = 📊 <b>Mahlzeit gesamt: { $cals } kcal</b>
        
        🥩 Eiweiß: { $prot }g | 🧈 Fett: { $fat }g
        🥨 Kohlenhydrate (Netto): { $carb }g
        🌿 Ballaststoffe: { $fiber }g
        { $alcohol -> [0] {""} *[other] 🍷 Alkohol: { $alcohol } kcal (leere Kalorien) }

meal-item-row-short = • { $name } ({ $weight }g) — { $cal } kcal

meal-saved-multi = ✅ <b>Zum Tagebuch hinzugefügt:</b>

meal-item-detailed = 🍽 <b>{ $name }</b> ({ $weight }g)
        🔥 { $cal } kcal
        🥩 { $prot }g | 🧈 { $fat }g
        🥨 Kohlenhydrate (Netto): { $carb }g
        🌿 Ballaststoffe: { $fiber }g
        { $alcohol -> [0] {""} *[other] 🍷 Alkohol: { $alcohol } kcal }

meal-saved-single = ✅ <b>Eintrag hinzugefügt:</b>

kb-correct-products = Produkte korrigieren

error-replace-failed = ❌ Ersetzen fehlgeschlagen
kb-edit-records = Einträge bearbeiten
kb-back-to-stats = ⬅️ Zurück zu Statistiken
daily-log-header = 🍽 Heutige Einträge:
error-item-not-found = ❌ Eintrag nicht gefunden oder bereits gelöscht.
item-deleted = 🗑 Eintrag gelöscht.
premium-promo = ⭐️ Upgrade auf Premium!

history-stats = 📊 Statistiken ({ $date })
    
    🔥 Kalorien: { $total_cal } / { $goal } kcal
    [{ $progress }] { $percent }%
    
    🥩 Protein: { $total_prot }g
    🧈 Fett: { $total_fat }g
    🍞 Kohlenhydrate (Net): { $net_carb }g
       └ Ballaststoffe: { $fiber }g (berücksichtigt 🌿)
    
    🍷 Alkohol: { $alcohol } kcal
    (separat erfasst, nicht in Makros)