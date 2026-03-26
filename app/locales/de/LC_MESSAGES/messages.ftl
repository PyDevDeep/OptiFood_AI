admin-err-bot-premium = ❌ Einem Bot kann kein Premium zugewiesen werden.
admin-err-format-manual = ❌ Format: /give_premium [ID oder @username] [Tage]
admin-err-format-reply = ❌ Format bei Antwort: /give_premium [Tage]
admin-err-invalid-days = ❌ Die Anzahl der Tage muss eine ganze Zahl sein.
admin-err-invalid-id = ❌ Ungültige Kennung.
admin-err-no-user = ❌ Benutzer konnte nicht ermittelt werden.
admin-err-user-not-found = ❌ Benutzer nicht in der Datenbank gefunden.
admin-success-premium = ✅ Benutzer { $ident_str } hat Premium bis zum { $date } erhalten.

barcode-found = 🍏 <b>{ $name }</b> ({ $brand })
    📊 <b>Pro 100g:</b>
    🔥 { $cal } kcal | 🥩 { $prot }g | 🧈 { $fat }g | 🍞 { $carb }g
    👇 <b>Wähle das Gewicht, das du gegessen hast:</b>

cancel-no-active = 🤷‍♂️ Keine aktiven Prozesse zum Abbrechen.
cancel-success = 🚫 <b>Aktion abgebrochen.</b>

correct-product-prompt = ✏️ <b>Gib den richtigen Produktnamen ein</b>
    Ich suche ihn in der Datenbank oder frage die KI. Das Gewicht bleibt gleich.
correct-product-text-only = ✏️ Bitte gib den Produktnamen als Text ein.

daily-log-header = 🍽 Heutige Einträge:
data-lost = ⚠️ Einige Daten könnten durch einen technischen Fehler verloren gegangen sein.

edit-error = ❌ Aktualisierung fehlgeschlagen.
edit-not-found = ❌ Eintrag zum Bearbeiten nicht gefunden.
edit-success = ✅ Aktualisiert: <b>{ $name }</b> ist jetzt { $weight }g
edit-weight-prompt = ✍️ <b>Neues Gewicht eingeben (Gramm):</b>

error-barcode-not-found = 🔍 Barcode <code>{ $barcode }</code> nicht gefunden.
error-data-integrity = ❌ Datentintegritätsfehler.
error-internal-error = ⚙️ Ein technischer Fehler ist aufgetreten. Wir arbeiten an einer Lösung.
error-item-not-found = ❌ Eintrag nicht gefunden oder bereits gelöscht.
error-no-items = ❌ Keine Produkte in der Anfrage gefunden.
error-recognition-failed = ❌ Essen konnte nicht erkannt werden. Versuche es anders zu beschreiben.
error-replace-failed = ❌ Eintrag konnte nicht ersetzt werden.
error-timeout = ⏳ System überlastet. Versuche es in einer Minute erneut.
error-unknown = ❌ Ein unbekannter Fehler ist aufgetreten.
error-vision-failed = 🤷‍♂️ KI konnte das Essen auf dem Foto nicht erkennen. Mache ein klareres Foto.
error-voice-too-long = ⚠️ Sprachnachricht ist zu lang.

fallback-brand-ai = 🤖 Künstliche Intelligenz
fallback-unknown-product = ❓ Unbekanntes Produkt

history-no-meals = 🍽 <b>Du hast heute noch nichts eingetragen.</b>
    Sende mir eine Beschreibung oder ein Foto!
history-stats =
    { $title }
    
    🔥 Kalorien: { $total_cal } / { $goal } kcal
    📈 Fortschritt: [{ $progress }] { $percent }%
    
    🥩 Eiweiß: { $total_prot }g
    🧈 Fett: { $total_fat }g
    🍞 Kohlenhydrate (Netto): { $net_carb }g
       └ Ballaststoffe: { $fiber }g (berücksichtigt 🌿)
    
    🍷 Alkohol: { $alcohol } kcal
    (separat aufgeführt, nicht in Makros enthalten)
history-user-not-found = ❌ Benutzer nicht gefunden. Bitte drücke /start.

item-deleted = 🗑 Produkt gelöscht.

kb-back = ⬅️ Zurück
kb-back-to-stats = ⬅️ Zurück zur Statistik
kb-buy-premium = 💎 Premium kaufen
kb-cancel = ❌ Abbrechen
kb-correct-product = ✏️ Name falsch: { $name }
kb-correct-products = 🔄 Produkt korrigieren
kb-correct-products-change = 🔄 Ändern
kb-delete-item = 🗑 Löschen
kb-edit-records = Einträge bearbeiten
kb-edit-weight = ✏️ Gewicht: { $name }
kb-language = Sprache ändern
kb-notifications = Benachrichtigungen
kb-premium = Premium / Abo
kb-profile = Mein Profil
kb-set-goal = 🎯 Ziel festlegen
kb-stat-day = Tag
kb-stat-month = 30 Tage
kb-stat-week = 7 Tage
kb-weight-100 = ⚖️ 100g
kb-weight-200 = ⚖️ 200g
kb-weight-300 = ⚖️ 300g
kb-weight-50 = ⚖️ 50g
kb-weight-custom = ✍️ Anderes Gewicht
kb-weight-pack = ⚖️ { $weight }g (Packung)

meal-deleted-completely = 🚫 Alle Produkte gelöscht. Mahlzeit abgebrochen.
meal-item-detailed = 🍽 <b>{ $name }</b> ({ $weight }g)
    🔥 { $cal } kcal
    🥩 { $prot }g | 🧈 { $fat }g
    🥨 Kohlenhydrate (Netto): { $carb }g
    🌿 Ballaststoffe: { $fiber }g{ $alcohol_str }
meal-item-row-short = • { $name } ({ $weight }g) — { $cal } kcal
meal-saved = ✅ <b>{ $prefix } im Tagebuch notiert:</b>
meal-saved-multi = ✅ <b>Zum Tagebuch hinzugefügt:</b>
meal-saved-single = ✅ <b>Eintrag hinzugefügt:</b>
meal-updated = 🔄 <b>Mahlzeit aktualisiert:</b>
meal-updated-multi = ✏️ <b>Tagebuch aktualisiert:</b>
meal-updated-single = ✏️ <b>Eintrag aktualisiert:</b>

menu-add-food = Essen hinzufügen
menu-dashboard = Dashboard
menu-mentor = Mentor / Tipps
menu-settings = Einstellungen
menu-weight = Gewicht

premium-promo = 💎 <b>OptiFood Premium</b>
    
    Entferne alle Limits:
    • Unbegrenzte Fotorekognition
    • Unbegrenzte Sprachnachrichten
    • Prioritärer Support

profile-prompt = 👤 Deine Profileinstellungen:
prompt-add-food = 🍏 Sende ein Foto oder schreibe/sage mir, was du gegessen hast.

quota-exceeded = ❌ Limit erreicht. Du hast { $limit } von { $limit } Versuchen verbraucht.
    💳 Hol dir Premium, um Limits aufzuheben.

save-error = ❌ Speichern fehlgeschlagen. Versuche es erneut.
save-success-detailed = ✅ <b>Notiert!</b>
    🍏 <b>{ $name }</b> ({ $weight }g)
    🔥 { $cal } kcal | 🥩 { $prot }g | 🧈 { $fat }g | 🍞 { $carb }g
save-success-short = ✅ Notiert: <b>{ $name }</b> ({ $weight }g)

settings-error = ❌ Fehler. Versuche zuerst /start zu drücken.
settings-invalid-goal = ❌ Bitte gib ein realistisches Kalorienziel ein (500 bis 20000).
settings-menu-text = ⚙️ <b>Einstellungen</b>
    Wähle einen Bereich zur Verwaltung deines Profils:
settings-profile = 🎯 <b>Zieleinstellungen</b>
    Gib dein tägliches Kalorienziel ein (z. B. 2000):
settings-success = ✅ Dein Ziel wurde gesetzt: <b>{ $goal } kcal</b>!

start-goal-suggestion = ⚙️ Für genaue Statistiken legen wir dein tägliches Kalorienziel fest:
start-welcome = 👋 <b>Hallo! Ich bin dein OptiFood KI-Assistent.</b>
    🍏 Sende mir ein Foto oder schreibe, was du gegessen hast.
    📊 Drücke /history für deine heutige Statistik.
start-welcome-back = <b>Willkommen zurück!</b> Ich bin bereit. Sende mir Text, Foto oder Sprache.
start-welcome-new = 👋 <b>Hallo! Ich bin OptiFood AI.</b> Richten wir deine Ziele ein. Nutze /profile.

stats-title-day = 📊 Statistik ({ $date })
stats-title-month = 📊 30-Tage-Schnitt ({ $date })
stats-title-week = 📊 7-Tage-Schnitt ({ $date })

status-analyzing-photo = 🔍 <b>Analysiere Foto...</b> (kann bis zu 15 Sek. dauern)
status-analyzing-text = 🧠 <b>Analysiere deinen Eintrag...</b>
status-listening-voice = 🎧 <b>Höre Nachricht ab...</b>

total-per-meal-detailed = 📊 <b>Gesamt für Mahlzeit: { $cals } kcal</b>
    🥩 Eiweiß: { $prot }g | 🧈 Fett: { $fat }g
    🥨 Kohlenhydrate (Netto): { $carb }g
    🌿 Ballaststoffe: { $fiber }g{ $alcohol_str }

voice-transcribed = 🗣 <b>Du hast gesagt:</b> <i>«{ $text }»</i>

weight-invalid = ❌ Gib eine gültige Zahl ein.
weight-prompt = ✍️ <b>Gewicht in Gramm eingeben (z. B. 150):</b>
mentor-analyzing = 🧠 Analysiere deinen Tag. Warte auf die Diagnose...
mentor-error = ❌ Der Mentor ist vorübergehend nicht erreichbar oder konnte die Daten nicht analysieren. Versuch es später noch einmal.

mentor-result = 
    🧠 <b>URTEIL:</b> { $verdict }
    
    🧊 <b>DIE BITTERE WAHRHEIT:</b> { $cold_truth }
    
    ⚡ <b>NÄCHSTER SCHRITT:</b> { $next_step }
meal-deleted = Mahlzeit erfolgreich gelöscht
weight-updated = Gewicht erfolgreich aktualisiert
error-access_denied = ❌ Sie haben keinen Zugriff auf diesen Datensatz
error-item_not_found = ❌ Datensatz nicht gefunden
error-meal_not_found = ❌ Mahlzeit nicht gefunden
error-user_not_found = ❌ Benutzer nicht gefunden