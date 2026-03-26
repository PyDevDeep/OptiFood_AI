admin-err-bot-premium = ❌ Impossible de donner le premium à un bot.
admin-err-format-manual = ❌ Format: /give_premium [ID ou @username] [jours]
admin-err-format-reply = ❌ Format pour réponse: /give_premium [jours]
admin-err-invalid-days = ❌ Le nombre de jours doit être un entier.
admin-err-invalid-id = ❌ Identifiant invalide.
admin-err-no-user = ❌ Impossible de déterminer l'utilisateur.
admin-err-user-not-found = ❌ Utilisateur non trouvé.
admin-success-premium = ✅ L'utilisateur { $ident_str } a reçu le premium jusqu'au { $date }.

barcode-found = 🍏 <b>{ $name }</b> ({ $brand })
    📊 <b>Pour 100g:</b>
    🔥 { $cal } kcal | 🥩 { $prot }g | 🧈 { $fat }g | 🍞 { $carb }g
    👇 <b>Choisis le poids consommé:</b>

cancel-no-active = 🤷‍♂️ Aucun processus actif à annuler.
cancel-success = 🚫 <b>Action annulée.</b>

correct-product-prompt = ✏️ <b>Entrez le nom correct du produit</b>
    Je le chercherai ou demanderai à l'IA. Le poids reste inchangé.
correct-product-text-only = ✏️ Veuillez entrer le nom du produit par écrit.

daily-log-header = 🍽 Entrées d'aujourd'hui:
data-lost = ⚠️ Des données ont pu être perdues suite à un problème technique.

edit-error = ❌ Échec de la mise à jour.
edit-not-found = ❌ Entrée introuvable pour modification.
edit-success = ✅ Mis à jour: <b>{ $name }</b> fait maintenant { $weight }g
edit-weight-prompt = ✍️ <b>Entrez le nouveau poids (grammes):</b>

error-barcode-not-found = 🔍 Code-barres <code>{ $barcode }</code> non trouvé.
error-data-integrity = ❌ Erreur d'intégrité des données.
error-internal-error = ⚙️ Erreur technique. Nous travaillons sur un correctif.
error-item-not-found = ❌ Entrée non trouvée ou déjà supprimée.
error-no-items = ❌ Aucun produit trouvé dans la requête.
error-recognition-failed = ❌ Impossible de reconnaître la nourriture.
error-replace-failed = ❌ Échec du remplacement de l'entrée.
error-timeout = ⏳ Système surchargé. Réessayez dans une minute.
error-unknown = ❌ Une erreur inconnue est survenue.
error-vision-failed = 🤷‍♂️ L'IA n'a pas reconnu la nourriture sur la photo.
error-voice-too-long = ⚠️ Le message vocal est trop long.

fallback-brand-ai = 🤖 Intelligence Artificielle
fallback-unknown-product = ❓ Produit inconnu

history-no-meals = 🍽 <b>Vous n'avez rien enregistré aujourd'hui.</b>
    Envoyez-moi une description ou une photo !
history-stats =
    { $title }
    
    🔥 Calories: { $total_cal } / { $goal } kcal
    📈 Progrès: [{ $progress }] { $percent }%
    
    🥩 Protéines: { $total_prot }g
    🧈 Lipides: { $total_fat }g
    🍞 Glucides (Net): { $net_carb }g
       └ Fibres: { $fiber }g (inclus 🌿)
    
    🍷 Alcool: { $alcohol } kcal
    (listé séparément, non inclus dans les macros)
history-user-not-found = ❌ Utilisateur introuvable. Veuillez cliquer sur /start.

item-deleted = 🗑 Produit supprimé.

kb-back = ⬅️ Retour
kb-back-to-stats = ⬅️ Retour aux stats
kb-buy-premium = 💎 Acheter Premium
kb-cancel = ❌ Annuler
kb-correct-product = ✏️ Nom incorrect: { $name }
kb-correct-products = 🔄 Corriger le produit
kb-correct-products-change = 🔄 Modifier
kb-delete-item = 🗑 Supprimer
kb-edit-records = Modifier les entrées
kb-edit-weight = ✏️ Poids: { $name }
kb-language = Changer la langue
kb-notifications = Notifications
kb-premium = Premium / Abonnement
kb-profile = Mon profil
kb-set-goal = 🎯 Définir l'objectif
kb-stat-day = Jour
kb-stat-month = 30 Jours
kb-stat-week = 7 Jours
kb-weight-100 = ⚖️ 100g
kb-weight-200 = ⚖️ 200g
kb-weight-300 = ⚖️ 300g
kb-weight-50 = ⚖️ 50g
kb-weight-custom = ✍️ Autre poids
kb-weight-pack = ⚖️ { $weight }g (Paquet)

meal-deleted-completely = 🚫 Tous les produits supprimés. Repas annulé.
meal-item-detailed = 🍽 <b>{ $name }</b> ({ $weight }g)
    🔥 { $cal } kcal
    🥩 { $prot }g | 🧈 { $fat }g
    🥨 Glucides (Net): { $carb }g
    🌿 Fibres: { $fiber }g{ $alcohol_str }
meal-item-row-short = • { $name } ({ $weight }g) — { $cal } kcal
meal-saved = ✅ <b>{ $prefix } enregistré dans le journal:</b>
meal-saved-multi = ✅ <b>Ajouté au journal:</b>
meal-saved-single = ✅ <b>Entrée ajoutée:</b>
meal-updated = 🔄 <b>Repas mis à jour:</b>
meal-updated-multi = ✏️ <b>Journal mis à jour:</b>
meal-updated-single = ✏️ <b>Entrée mise à jour:</b>

menu-add-food = Ajouter à manger
menu-dashboard = Tableau de bord
menu-mentor = Mentor / Conseils
menu-settings = Paramètres
menu-weight = Poids

premium-promo = 💎 <b>OptiFood Premium</b>
    
    Supprimez toutes les limites:
    • Reconnaissance photo illimitée
    • Messages vocaux illimités
    • Support prioritaire

profile-prompt = 👤 Paramètres de profil:
prompt-add-food = 🍏 Envoyez une photo ou dites-moi ce que vous avez mangé.

quota-exceeded = ❌ Limite atteinte ({ $limit }/{ $limit }).
    💳 Passez au Premium pour lever les limites.

save-error = ❌ Échec de l'enregistrement. Réessayez.
save-success-detailed = ✅ <b>Enregistré !</b>
    🍏 <b>{ $name }</b> ({ $weight }g)
    🔥 { $cal } kcal | 🥩 { $prot }g | 🧈 { $fat }g | 🍞 { $carb }g
save-success-short = ✅ Enregistré: <b>{ $name }</b> ({ $weight }g)

settings-error = ❌ Erreur. Essayez d'abord /start.
settings-invalid-goal = ❌ Entrez un objectif réaliste (500 à 20000).
settings-menu-text = ⚙️ <b>Paramètres</b>
    Gérez votre profil et les options du bot:
settings-profile = 🎯 <b>Objectif</b>
    Entrez votre objectif calorique journalier (ex: 2000):
settings-success = ✅ Objectif défini: <b>{ $goal } kcal</b> !

start-goal-suggestion = ⚙️ Définissons votre objectif calorique journalier :
start-welcome = 👋 <b>Bonjour ! Je suis votre assistant OptiFood IA.</b>
    🍏 Envoyez une photo ou écrivez ce que vous avez mangé.
    📊 Cliquez sur /history pour vos stats.
start-welcome-back = <b>Bon retour !</b> Je suis prêt. Texte, photo ou voix.
start-welcome-new = 👋 <b>Bonjour ! Je suis OptiFood AI.</b> Configurons vos objectifs via /profile.

stats-title-day = 📊 Statistiques ({ $date })
stats-title-month = 📊 Moyenne sur 30 jours ({ $date })
stats-title-week = 📊 Moyenne sur 7 jours ({ $date })

status-analyzing-photo = 🔍 <b>Analyse de la photo...</b> (max 15s)
status-analyzing-text = 🧠 <b>Analyse de votre saisie...</b>
status-listening-voice = 🎧 <b>Écoute du message...</b>

total-per-meal-detailed = 📊 <b>Total du repas: { $cals } kcal</b>
    🥩 Protéines: { $prot }g | 🧈 Lipides: { $fat }g
    🥨 Glucides (Net): { $carb }g
    🌿 Fibres: { $fiber }g{ $alcohol_str }

voice-transcribed = 🗣 <b>Vous avez dit :</b> <i>«{ $text }»</i>

weight-invalid = ❌ Entrez un nombre valide.
weight-prompt = ✍️ <b>Entrez le poids en grammes (ex: 150):</b>
mentor-analyzing = 🧠 Analyse de ta journée. En attente du diagnostic...
mentor-error = ❌ Le mentor est temporairement indisponible ou n'a pas pu analyser les données. Réessaie plus tard.

mentor-result = 
    🧠 <b>VERDICT :</b> { $verdict }
    
    🧊 <b>LA DURE VÉRITÉ :</b> { $cold_truth }
    
    ⚡ <b>PROCHAINE ÉTAPE :</b> { $next_step }
meal-deleted = Repas supprimé avec succès
weight-updated = Poids mis à jour avec succès
error-access_denied = ❌ Vous n'avez pas accès à cet enregistrement
error-item_not_found = ❌ Enregistrement non trouvé
error-meal_not_found = ❌ Repas non trouvé
error-user_not_found = ❌ Utilisateur non trouvé