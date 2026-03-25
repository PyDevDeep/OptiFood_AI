## --- Sezione: Benvenuto e Onboarding ---

start-welcome = 👋 <b>Ciao! Sono il tuo assistente AI OptiFood.</b>
    
    🍏 Inviami una foto dell'etichetta o scrivi semplicemente cosa hai mangiato.
    📊 Premi /history per vedere le tue statistiche di oggi.

start-welcome-new = 👋 <b>Ciao! Sono OptiFood AI.</b> Impostiamo i tuoi obiettivi. Usa il comando /profile.

start-welcome-back = <b>Bentornato!</b> Sono pronto a registrare i tuoi pasti. Inviami un testo, una foto o un messaggio vocale.

## --- Sezione: Impostazioni profilo ---

settings-profile = 🎯 <b>Impostazioni Obiettivi</b>
    
    Inserisci il tuo obiettivo calorico giornaliero (es: 2000):

settings-invalid-goal = ❌ Inserisci un numero di calorie valido (da 500 a 20000).

settings-success = ✅ Il tuo obiettivo giornaliero è stato impostato con successo: <b>{ $goal } kcal</b>!

settings-error = ❌ Si è verificato un errore. Per favore, prova prima a premere /start.

## --- Sezione: Registrazione Pasti (Analisi e Salvataggio) ---

status-analyzing-photo = 🔍 <b>Analisi della foto...</b> (può richiedere fino a 15 secondi)
status-analyzing-text = 🧠 <b>Analisi del tuo messaggio...</b>
status-listening-voice = 🎧 <b>Ascolto del messaggio vocale...</b>

voice-transcribed = 🗣 <b>Hai detto:</b> <i>"{ $text }"</i>

barcode-found = 🍏 <b>{ $name }</b> ({ $brand })
    
    📊 <b>Per 100g:</b>
    🔥 { $cal } kcal | 🥩 { $prot }g | 🧈 { $fat }g | 🍞 { $carb }g
    
    👇 <b>Seleziona il peso che hai consumato:</b>

meal-saved = ✅ <b>{ $prefix } salvato nel diario:</b>
total-per-meal = 📊 <b>Totale pasto:</b> { $cals } kcal | 🥩 { $prot }g | 🧈 { $fat }g | 🍞 { $carb }g

save-success-detailed = ✅ <b>Salvato!</b>
    
    🍏 <b>{ $name }</b> ({ $weight }g)
    🔥 { $cal } kcal | 🥩 { $prot }g | 🧈 { $fat }g | 🍞 { $carb }g

save-success-short = ✅ Salvato: <b>{ $name }</b> ({ $weight }g)

meal-item-row = 🍽 <b>{ $name }</b> ({ $weight }g)
    🔥 { $cal } kcal | 🥩 { $prot }g | 🧈 { $fat }g | 🍞 { $carb }g

meal-updated = 🔄 <b>Pasto aggiornato:</b>

## --- Sezione: Statistiche e Cronologia ---

history-user-not-found = ❌ Non ti ho trovato nel database. Per favore, premi /start.

history-no-meals = 🍽 <b>Oggi non hai ancora registrato nulla.</b>
    Inviami una descrizione del cibo o una foto!

history-stats = 📊 <b>Le tue statistiche di oggi ({ $date }):</b>
    
    🎯 <b>Progresso:</b> [{ $progress }] { $percent }%
    🔥 <b>Calorie:</b> { $total_cal } / { $goal } kcal
    🍽 <b>Rimanenti:</b> { $left_cal } kcal
    
    🥩 <b>Proteine:</b> { $total_prot } g
    🧈 <b>Grassi:</b> { $total_fat } g
    🍞 <b>Carboidrati:</b> { $total_carb } g

## --- Sezione: Modifica e Azioni ---

weight-prompt = ✍️ <b>Inserisci il peso in grammi (es: 150):</b>
weight-invalid = ❌ Inserisci un numero valido.

edit-weight-prompt = ✍️ <b>Inserisci il nuovo peso (grammi):</b>
edit-not-found = ❌ Impossibile trovare la voce da modificare.
edit-success = ✅ Aggiornato: <b>{ $name }</b> ora è { $weight }g
edit-error = ❌ Aggiornamento fallito.

correct-product-prompt = ✏️ <b>Inserisci il nome corretto del prodotto</b>
    Lo cercherò nel database o chiederò all'AI. Il peso della porzione rimarrà invariato.

correct-product-text-only = ✏️ Per favore, inserisci il nome del prodotto come testo.

cancel-no-active = 🤷‍♂️ Nessun processo attivo da annullare.
cancel-success = 🚫 <b>Azione annullata.</b>

item-deleted = 🗑 Prodotto eliminato.
meal-deleted-completely = 🚫 Tutti i prodotti eliminati. Registrazione del pasto annullata.

## --- Sezione: Errori ---

error-recognition-failed = ❌ Impossibile riconoscere il cibo. Prova a descriverlo diversamente.
error-vision-failed = 🤷‍♂️ L'AI non ha riconosciuto il cibo in questa foto. Prova uno scatto più chiaro o usa il testo.
error-barcode-not-found = 🔍 Codice a barre <code>{ $barcode }</code> non trovato.
error-no-items = ❌ Nessun prodotto trovato nella tua richiesta.
error-timeout = ⏳ Sistema sovraccarico. Riprova tra un minuto.
error-voice-too-long = ⚠️ Il messaggio vocale è troppo lungo.
error-data-integrity = ❌ Errore di integrità dei dati. Contatta l'assistenza.
error-internal = ⚙️ Si è verificato un errore tecnico. Ci stiamo già lavorando.
error-unknown = ❌ Si è verificato un errore sconosciuto.
error-internal-error = ⚙️ Errore interno del sistema.

## --- Sezione: Tastiere ---

kb-weight-pack = ⚖️ { $weight }g (Confezione)
kb-weight-custom = ✍️ Altro peso
kb-edit-weight = ✏️ Peso: { $name }
kb-weight-50 = ⚖️ 50g
kb-weight-100 = ⚖️ 100g
kb-weight-200 = ⚖️ 200g
kb-weight-300 = ⚖️ 300g
kb-cancel = ❌ Annulla
kb-back = ⬅️ Indietro
kb-delete-item = ❌ Elimina
kb-correct-product = ✏️ Nome errato: { $name }
kb-correct-products-change = 🔄 Modifica

## --- Sezione: Fallback ---

fallback-brand-ai = 🤖 Intelligenza Artificiale
fallback-unknown-product = ❓ Prodotto sconosciuto
## --- Section: Admin ---
admin-err-no-user = ❌ Impossibile determinare l'utente da questo messaggio.
admin-err-bot-premium = ❌ Impossibile assegnare il premium a un bot.
admin-err-format-reply = ❌ Formato per la risposta: /give_premium [giorni]
admin-err-format-manual = ❌ Formato: /give_premium [ID o @username] [giorni]
admin-err-invalid-id = ❌ Identificatore non valido.
admin-err-invalid-days = ❌ Il numero di giorni deve essere un numero intero.
admin-success-premium = ✅ Premium assegnato all'utente { $ident_str } fino al { $date }.
admin-err-user-not-found = ❌ Utente non trovato nel database.

## --- Section: Subscriptions ---
quota-exceeded = ❌ Limite raggiunto. Hai utilizzato { $limit } su { $limit } tentativi per questo tipo di contenuto.
    
    💳 Passa a Premium per rimuovere i limiti.
kb-buy-premium = 💎 Acquista Premium

## --- Section: User Profile ---
profile-prompt = 👤 Impostazioni del tuo profilo:
save-error = ❌ Errore nel salvataggio dei dati.
data-lost = ⚠️ Possibile perdita di dati (errore tecnico).
prompt-add-food = 🍏 Inviami una foto dell'etichetta o dimmi semplicemente cosa hai mangiato.

settings-menu-text = ⚙️ <b>Impostazioni</b>
        Seleziona una sezione per gestire il tuo profilo e i parametri del bot:

kb-notifications = Notifiche

kb-language = Cambia lingua

kb-profile = Il mio profilo

kb-premium = Premium / Abbonamento

menu-add-food = Aggiungi cibo

menu-mentor = Mentore / Suggerimenti

menu-weight = Peso

kb-edit-records = Modifica record

menu-dashboard = Dashboard giornaliera

menu-settings = Impostazioni

total-per-meal-detailed = 📊 <b>Totale pasto: { $cals } kcal</b>
        
        🥩 Proteine: { $prot }g | 🧈 Grassi: { $fat }g
        🥨 Carboidrati (Netti): { $carb }g
        🌿 Fibre: { $fiber }g
        { $alcohol -> [0] {""} *[other] 🍷 Alcol: { $alcohol } kcal (calorie vuote) }

meal-item-row-short = • { $name } ({ $weight }g) — { $cal } kcal

meal-saved-multi = ✅ <b>Aggiunto al diario:</b>

meal-item-detailed = 🍽 <b>{ $name }</b> ({ $weight }g)
        🔥 { $cal } kcal
        🥩 { $prot }g | 🧈 { $fat }g
        🥨 Carboidrati (Netti): { $carb }g
        🌿 Fibre: { $fiber }g
        { $alcohol -> [0] {""} *[other] 🍷 Alcol: { $alcohol } kcal }

meal-saved-single = ✅ <b>Record aggiunto:</b>

kb-correct-products = Correggi i prodotti

error-replace-failed = ❌ Sostituzione fallita
kb-edit-records = Modifica i record
kb-back-to-stats = ⬅️ Torna alle statistiche
daily-log-header = 🍽 Record di oggi:
error-item-not-found = ❌ Record non trovato o già eliminato.
item-deleted = 🗑 Record eliminato.
premium-promo = ⭐️ Passa a Premium!

history-stats = 📊 Statistiche ({ $date })
    
    🔥 Calorie: { $total_cal } / { $goal } kcal
    [{ $progress }] { $percent }%
    
    🥩 Proteine: { $total_prot }g
    🧈 Grassi: { $total_fat }g
    🍞 Carboidrati (Netti): { $net_carb }g
       └ Fibre: { $fiber }g (già detratte 🌿)
    
    🍷 Alcol: { $alcohol } kcal
    (monitorato separatamente, non nei macro)