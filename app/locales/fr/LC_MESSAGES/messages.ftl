## --- Section: Bienvenue et Onboarding ---

start-welcome = 👋 <b>Salut ! Je suis ton assistant OptiFood AI.</b>
    
    🍏 Envoie-moi une photo d'étiquette ou écris simplement ce que tu as mangé.
    📊 Appuie sur /history pour voir tes statistiques du jour.

start-welcome-new = 👋 <b>Salut ! Je suis OptiFood AI.</b> Configuron tes objectifs. Utilise la commande /profile.

start-welcome-back = <b>Bon retour !</b> Je suis prêt à enregistrer tes repas. Envoie-moi un texte, une photo ou un message vocal.

## --- Section: Paramètres du profil ---

settings-profile = 🎯 <b>Paramètres des objectifs</b>
    
    Saisis ton objectif calorique quotidien (ex : 2000) :

settings-invalid-goal = ❌ Veuillez saisir un nombre de calories valide (entre 500 et 20000).

settings-success = ✅ Ton objectif quotidien a été configuré avec succès : <b>{ $goal } kcal</b> !

settings-error = ❌ Une erreur est survenue. Veuillez d'abord appuyer sur /start.

## --- Section: Enregistrement des repas (Analyse et Sauvegarde) ---

status-analyzing-photo = 🔍 <b>Analyse de la photo en cours...</b> (cela peut prendre jusqu'à 15 secondes)
status-analyzing-text = 🧠 <b>Analyse de ton message en cours...</b>
status-listening-voice = 🎧 <b>Écoute du message vocal...</b>

voice-transcribed = 🗣 <b>Tu as dit :</b> <i>« { $text } »</i>

barcode-found = 🍏 <b>{ $name }</b> ({ $brand })
    
    📊 <b>Pour 100g :</b>
    🔥 { $cal } kcal | 🥩 { $prot }g | 🧈 { $fat }g | 🍞 { $carb }g
    
    👇 <b>Sélectionne le poids consommé :</b>

meal-saved = ✅ <b>{ $prefix } enregistré dans le journal :</b>
total-per-meal = 📊 <b>Total du repas :</b> { $cals } kcal | 🥩 { $prot }g | 🧈 { $fat }g | 🍞 { $carb }g

save-success-detailed = ✅ <b>Enregistré !</b>
    
    🍏 <b>{ $name }</b> ({ $weight }g)
    🔥 { $cal } kcal | 🥩 { $prot }g | 🧈 { $fat }g | 🍞 { $carb }g

save-success-short = ✅ Enregistré : <b>{ $name }</b> ({ $weight }g)

meal-item-row = 🍽 <b>{ $name }</b> ({ $weight }g)
    🔥 { $cal } kcal | 🥩 { $prot }g | 🧈 { $fat }g | 🍞 { $carb }g

meal-updated = 🔄 <b>Repas mis à jour :</b>

## --- Section: Statistiques et Historique ---

history-user-not-found = ❌ Je ne t'ai pas trouvé dans la base de données. Appuie sur /start.

history-no-meals = 🍽 <b>Tu n'as encore rien enregistré aujourd'hui.</b>
    Envoie-moi une description de ton repas ou une photo !

history-stats = 📊 <b>Tes statistiques d'aujourd'hui ({ $date }) :</b>
    
    🎯 <b>Progression :</b> [{ $progress }] { $percent }%
    🔥 <b>Calories :</b> { $total_cal } / { $goal } kcal
    🍽 <b>Restant :</b> { $left_cal } kcal
    
    🥩 <b>Protéines :</b> { $total_prot } g
    🧈 <b>Lipides :</b> { $total_fat } g
    🍞 <b>Glucides :</b> { $total_carb } g

## --- Section: Modification et Actions ---

weight-prompt = ✍️ <b>Saisis le poids en grammes (ex : 150) :</b>
weight-invalid = ❌ Veuillez saisir un nombre valide.

edit-weight-prompt = ✍️ <b>Saisis le nouveau poids (grammes) :</b>
edit-not-found = ❌ Impossible de trouver l'enregistrement à modifier.
edit-success = ✅ Mis à jour : <b>{ $name }</b> fait maintenant { $weight }g
edit-error = ❌ Échec de la mise à jour.

correct-product-prompt = ✏️ <b>Saisis le nom correct du produit</b>
    Je le chercherai dans la base de données ou je demanderai à l'IA. Le poids de la portion restera inchangé.

correct-product-text-only = ✏️ Veuillez saisir le nom du produit sous forme de texte.

cancel-no-active = 🤷‍♂️ Aucun processus actif à annuler.
cancel-success = 🚫 <b>Action annulée.</b>

item-deleted = 🗑 Produit supprimé.
meal-deleted-completely = 🚫 Tous les produits ont été supprimés. Enregistrement du repas annulé.

## --- Section: Erreurs ---

error-recognition-failed = ❌ Impossible de reconnaître la nourriture. Essaie de la décrire différemment.
error-vision-failed = 🤷‍♂️ L'IA n'a pas pu reconnaître la nourriture sur cette photo. Essaie une photo plus nette ou utilise le texte.
error-barcode-not-found = 🔍 Code-barres <code>{ $barcode }</code> non trouvé.
error-no-items = ❌ Aucun produit trouvé dans ta demande.
error-timeout = ⏳ Système surchargé. Réessaie dans une minute.
error-voice-too-long = ⚠️ Le message vocal est trop long.
error-data-integrity = ❌ Erreur d'intégrité des données. Contacte le support.
error-internal = ⚙️ Une erreur technique est survenue. Nous y travaillons déjà.
error-unknown = ❌ Une erreur inconnue est survenue.
error-internal-error = ⚙️ Erreur interne.

## --- Section: Claviers ---

kb-weight-pack = ⚖️ { $weight }g (Emballage)
kb-weight-custom = ✍️ Autre poids
kb-edit-weight = ✏️ Poids : { $name }
kb-weight-50 = ⚖️ 50g
kb-weight-100 = ⚖️ 100g
kb-weight-200 = ⚖️ 200g
kb-weight-300 = ⚖️ 300g
kb-cancel = ❌ Annuler
kb-back = ⬅️ Retour
kb-delete-item = 🗑 Supprimer
kb-correct-product = ✏️ Nom incorrect : { $name }
kb-correct-products-change = 🔄 Modifier

## --- Section: Fallback ---

fallback-brand-ai = 🤖 Intelligence Artificielle
fallback-unknown-product = ❓ Produit inconnu

## --- Section: Subscriptions --
quota-exceeded = ❌ Limite atteinte ({ $limit }/{ $limit }). Passez au Premium.
kb-buy-premium = 💎 Acheter Premium

## --- Section: User Profile ---
profile-prompt = 👤 Paramètres de votre profil :
save-error = ❌ Échec de l'enregistrement des données.
data-lost = ⚠️ Données potentiellement perdues (erreur technique).

## --- Section: Admin ---
admin-err-no-user = ❌ Utilisateur non identifié.
admin-err-bot-premium = ❌ Pas de premium pour les bots.
admin-err-format-reply = ❌ Format : /give_premium [jours]
admin-err-format-manual = ❌ Format : /give_premium [ID] [jours]
admin-err-invalid-id = ❌ ID invalide.
admin-err-invalid-days = ❌ Nombre de jours invalide.
admin-err-user-not-found = ❌ Utilisateur introuvable.
admin-success-premium = ✅ Utilisateur { $ident_str } a reçu un premium jusqu'à { $date }.
prompt-add-food = 🍏 Envoie-moi une photo de l'étiquette ou dis-moi simplement ce que tu as mangé.

settings-menu-text = ⚙️ <b>Paramètres</b>
        Choisissez une section pour gérer votre profil et les paramètres du bot :

kb-notifications = Notifications

kb-language = Changer la langue

kb-profile = Mon profil

kb-premium = Premium / Abonnement

menu-add-food = Ajouter de la nourriture

menu-mentor = Mentor / Conseils

menu-weight = Poids

kb-edit-records = Modifier les entrées

menu-dashboard = Tableau de bord du jour

menu-settings = Paramètres

total-per-meal-detailed = 📊 <b>Total du repas : { $cals } kcal</b>
        
        🥩 Protéines : { $prot }g | 🧈 Lipides : { $fat }g
        🥨 Glucides (Nets) : { $carb }g
        🌿 Fibres : { $fiber }g
        { $alcohol -> [0] {""} *[other] 🍷 Alcool : { $alcohol } kcal (calories vides) }

meal-item-row-short = • { $name } ({ $weight }g) — { $cal } kcal

meal-saved-multi = ✅ <b>Ajouté au journal :</b>

meal-item-detailed = 🍽 <b>{ $name }</b> ({ $weight }g)
        🔥 { $cal } kcal
        🥩 { $prot }g | 🧈 { $fat }g
        🥨 Glucides (Nets) : { $carb }g
        🌿 Fibres : { $fiber }g
        { $alcohol -> [0] {""} *[other] 🍷 Alcool : { $alcohol } kcal }

meal-saved-single = ✅ <b>Entrée ajoutée :</b>

kb-correct-products = Corriger les produits

error-replace-failed = ❌ Échec du remplacement
kb-edit-records = Modifier les entrées
kb-back-to-stats = ⬅️ Retour aux statistiques
daily-log-header = 🍽 Entrées d'aujourd'hui :
error-item-not-found = ❌ Entrée introuvable ou déjà supprimée.
item-deleted = 🗑 Entrée supprimée.
premium-promo = ⭐️ Passez à Premium !

history-stats = 📊 Statistiques ({ $date })
    
    🔥 Calories : { $total_cal } / { $goal } kcal
    [{ $progress }] { $percent }%
    
    🥩 Protéines : { $total_prot }g
    🧈 Graisses : { $total_fat }g
    🍞 Glucides (Net) : { $net_carb }g
       └ Fibres : { $fiber }g (déjà déduit 🌿)
    
    🍷 Alcool : { $alcohol } kcal
    (suivi séparément, pas dans les macros)