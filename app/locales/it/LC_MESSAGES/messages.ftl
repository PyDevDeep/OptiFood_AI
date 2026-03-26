admin-err-bot-premium = ❌ Non è possibile assegnare il premium a un bot.
admin-err-format-manual = ❌ Formato: /give_premium [ID o @username] [giorni]
admin-err-format-reply = ❌ Formato in risposta: /give_premium [giorni]
admin-err-invalid-days = ❌ Il numero di giorni deve essere un intero.
admin-err-invalid-id = ❌ Identificativo non valido.
admin-err-no-user = ❌ Impossibile determinare l'utente.
admin-err-user-not-found = ❌ Utente non trovato nel database.
admin-success-premium = ✅ L'utente { $ident_str } ha ricevuto il premium fino al { $date }.

barcode-found = 🍏 <b>{ $name }</b> ({ $brand })
    📊 <b>Per 100g:</b>
    🔥 { $cal } kcal | 🥩 { $prot }g | 🧈 { $fat }g | 🍞 { $carb }g
    👇 <b>Scegli il peso consumato:</b>

cancel-no-active = 🤷‍♂️ Nessun processo attivo da annullare.
cancel-success = 🚫 <b>Azione annullata.</b>

correct-product-prompt = ✏️ <b>Inserisci il nome corretto del prodotto</b>
    Lo cercherò nel database o chiederò all'IA. Il peso rimarrà invariato.
correct-product-text-only = ✏️ Inserisci il nome del prodotto via testo.

daily-log-header = 🍽 Voci di oggi:
data-lost = ⚠️ Alcuni dati potrebbero essere andati persi per un errore tecnico.

edit-error = ❌ Aggiornamento fallito.
edit-not-found = ❌ Voce non trovata per la modifica.
edit-success = ✅ Aggiornato: <b>{ $name }</b> ora è { $weight }g
edit-weight-prompt = ✍️ <b>Inserisci il nuovo peso (grammi):</b>

error-barcode-not-found = 🔍 Codice a barre <code>{ $barcode }</code> non trovato.
error-data-integrity = ❌ Errore di integrità dei dati.
error-internal-error = ⚙️ Errore tecnico. Stiamo lavorando a una soluzione.
error-item-not-found = ❌ Voce non trovata o già eliminata.
error-no-items = ❌ Nessun prodotto trovato nella richiesta.
error-recognition-failed = ❌ Impossibile riconoscere il cibo. Prova a descriverlo diversamente.
error-replace-failed = ❌ Impossibile sostituire la voce.
error-timeout = ⏳ Sistema sovraccarico. Riprova tra un minuto.
error-unknown = ❌ Si è verificato un errore sconosciuto.
error-vision-failed = 🤷‍♂️ L'IA non ha riconosciuto il cibo nella foto.
error-voice-too-long = ⚠️ Il messaggio vocale è troppo lungo.

fallback-brand-ai = 🤖 Intelligenza Artificiale
fallback-unknown-product = ❓ Prodotto sconosciuto

history-no-meals = 🍽 <b>Non hai registrato nulla oggi.</b>
    Inviami una descrizione o una foto!
history-stats =
    { $title }
    
    🔥 Calorie: { $total_cal } / { $goal } kcal
    📈 Progresso: [{ $progress }] { $percent }%
    
    🥩 Proteine: { $total_prot }g
    🧈 Grassi: { $total_fat }g
    🍞 Carboidrati (Net): { $net_carb }g
       └ Fibre: { $fiber }g (incluse 🌿)
    
    🍷 Alcol: { $alcohol } kcal
    (elencato separatamente, non incluso nei macro)
history-user-not-found = ❌ Utente non trovato. Premi /start.

item-deleted = 🗑 Prodotto eliminato.

kb-back = ⬅️ Indietro
kb-back-to-stats = ⬅️ Torna alle statistiche
kb-buy-premium = 💎 Acquista Premium
kb-cancel = ❌ Annulla
kb-correct-product = ✏️ Nome errato: { $name }
kb-correct-products = 🔄 Correggi prodotto
kb-correct-products-change = 🔄 Modifica
kb-delete-item = 🗑 Elimina
kb-edit-records = Modifica voci
kb-edit-weight = ✏️ Peso: { $name }
kb-language = Cambia lingua
kb-notifications = Notifiche
kb-premium = Premium / Abbonamento
kb-profile = Il mio profilo
kb-set-goal = 🎯 Imposta obiettivo
kb-stat-day = Giorno
kb-stat-month = 30 Giorni
kb-stat-week = 7 Giorni
kb-weight-100 = ⚖️ 100g
kb-weight-200 = ⚖️ 200g
kb-weight-300 = ⚖️ 300g
kb-weight-50 = ⚖️ 50g
kb-weight-custom = ✍️ Altro peso
kb-weight-pack = ⚖️ { $weight }g (Confezione)

meal-deleted-completely = 🚫 Tutti i prodotti eliminati. Pasto annullato.
meal-item-detailed = 🍽 <b>{ $name }</b> ({ $weight }g)
    🔥 { $cal } kcal
    🥩 { $prot }g | 🧈 { $fat }g
    🥨 Carboidrati (Net): { $carb }g
    🌿 Fibre: { $fiber }g{ $alcohol_str }
meal-item-row-short = • { $name } ({ $weight }g) — { $cal } kcal
meal-saved = ✅ <b>{ $prefix } registrato nel diario:</b>
meal-saved-multi = ✅ <b>Aggiunto al diario:</b>
meal-saved-single = ✅ <b>Voce aggiunta:</b>
meal-updated = 🔄 <b>Pasto aggiornato:</b>
meal-updated-multi = ✏️ <b>Diario aggiornato:</b>
meal-updated-single = ✏️ <b>Voce aggiornata:</b>

menu-add-food = Aggiungi cibo
menu-dashboard = Dashboard
menu-mentor = Mentor / Consigli
menu-settings = Impostazioni
menu-weight = Peso

premium-promo = 💎 <b>OptiFood Premium</b>
    
    Rimuovi ogni limite:
    • Riconoscimento foto illimitato
    • Messaggi vocali illimitati
    • Supporto prioritario

profile-prompt = 👤 Impostazioni profilo:
prompt-add-food = 🍏 Inviami una foto o scrivi/di' cosa hai mangiato.

quota-exceeded = ❌ Limite raggiunto ({ $limit }/{ $limit }).
    💳 Passa a Premium per rimuovere i limiti.

save-error = ❌ Errore nel salvataggio. Riprova.
save-success-detailed = ✅ <b>Registrato!</b>
    🍏 <b>{ $name }</b> ({ $weight }g)
    🔥 { $cal } kcal | 🥩 { $prot }g | 🧈 { $fat }g | 🍞 { $carb }g
save-success-short = ✅ Registrato: <b>{ $name }</b> ({ $weight }g)

settings-error = ❌ Errore. Prova a premere /start.
settings-invalid-goal = ❌ Inserisci un obiettivo realistico (500-20000).
settings-menu-text = ⚙️ <b>Impostazioni</b>
    Gestisci il tuo profilo e i parametri del bot:
settings-profile = 🎯 <b>Obiettivo</b>
    Inserisci l'obiettivo calorico giornaliero (es: 2000):
settings-success = ✅ Obiettivo impostato: <b>{ $goal } kcal</b>!

start-goal-suggestion = ⚙️ Impostiamo subito il tuo obiettivo calorico giornaliero:
start-welcome = 👋 <b>Ciao! Sono il tuo assistente OptiFood IA.</b>
    🍏 Inviami una foto o scrivi cosa hai mangiato.
    📊 Premi /history per le tue statistiche di oggi.
start-welcome-back = <b>Bentornato!</b> Sono pronto. Testo, foto o voce.
start-welcome-new = 👋 <b>Ciao! Sono OptiFood AI.</b> Impostiamo i tuoi obiettivi con /profile.

stats-title-day = 📊 Statistiche ({ $date })
stats-title-month = 📊 Media 30 giorni ({ $date })
stats-title-week = 📊 Media 7 giorni ({ $date })

status-analyzing-photo = 🔍 <b>Analisi foto...</b> (max 15s)
status-analyzing-text = 🧠 <b>Analisi della richiesta...</b>
status-listening-voice = 🎧 <b>Ascolto messaggio...</b>

total-per-meal-detailed = 📊 <b>Totale pasto: { $cals } kcal</b>
    🥩 Proteine: { $prot }g | 🧈 Grassi: { $fat }g
    🥨 Carboidrati (Net): { $carb }g
    🌿 Fibre: { $fiber }g{ $alcohol_str }

voice-transcribed = 🗣 <b>Hai detto:</b> <i>«{ $text }»</i>

weight-invalid = ❌ Inserisci un numero valido.
weight-prompt = ✍️ <b>Inserisci il peso in grammi (es: 150):</b>
mentor-analyzing = 🧠 Analizzo la tua giornata. In attesa della diagnosi...
mentor-error = ❌ Il mentore è temporaneamente non disponibile o non è riuscito ad analizzare i dati. Riprova più tardi.

mentor-result = 
    🧠 <b>VERDETTO:</b> { $verdict }
    
    🧊 <b>LA CRUDA VERITÀ:</b> { $cold_truth }
    
    ⚡ <b>PROSSIMO PASSO:</b> { $next_step }
meal-deleted = Pasto eliminato con successo
weight-updated = Peso aggiornato con successo
error-access_denied = ❌ Non hai accesso a questo record
error-item_not_found = ❌ Record non trovato
error-meal_not_found = ❌ Pasto non trovato
error-user_not_found = ❌ Utente non trovato