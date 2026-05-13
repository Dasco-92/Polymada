# bot.py
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes, ConversationHandler, MessageHandler, filters
from scheduler import start_scheduler

import config
from database import init_db, get_or_create_joueur, creer_marche, get_marches_ouverts, get_marche, get_classement, fermer_marche, resoudre_paris, get_paris_actifs
from game_engine import verifier_aumone, enregistrer_paris, calculer_gain
from medieval_text import salutation, felicitation, insulte, aumone, get_titre

logging.basicConfig(level=logging.INFO)

# États pour ConversationHandler
CREER_TITRE, CREER_ISSUE_A, CREER_ISSUE_B, CREER_COTE_A, CREER_COTE_B, CREER_COTE_NUL, CREER_SOURCE = range(7)
PARIER_CHOIX, PARIER_MONTANT = range(2)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    joueur = get_or_create_joueur(user.id, user.username or user.first_name)
    
    # Vérifier aumône
    donne, montant = verifier_aumone(user.id)
    msg_aumone = ""
    if donne:
        msg_aumone = f"\n\n🏰 {aumone(montant)}"
    
    text = (
        f"⚔️ {salutation()}\n\n"
        f"Bienvenue à la **Cour des Prophètes**, {user.first_name}.\n"
        f"Vous commencez avec **{joueur['solde']} Sous du Royaume**.\n\n"
        f"📜 Commandes disponibles :\n"
        f"/marches — Voir les prophéties ouvertes\n"
        f"/parier — Placer une prophétie\n"
        f"/profil — Votre blason\n"
        f"/classement — Le Tableau d'Honneur\n"
        f"/creer — Créer une prophétie\n"
        f"/mesparis — Vos paris en cours"
        f"{msg_aumone}"
    )
    await update.message.reply_text(text, parse_mode="Markdown")

async def profil(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    joueur = get_or_create_joueur(user.id, user.username or user.first_name)
    classement = get_classement()
    rang = next((i+1 for i, j in enumerate(classement) if j["user_id"] == user.id), "?")
    titre = get_titre(rang, joueur["solde"], config.CAPITAL_INITIAL)
    
    text = (
        f"🛡️ **Blason de {joueur['username']}**\n\n"
        f"💰 Sous du Royaume : **{joueur['solde']}**\n"
        f"🏆 Rang : **#{rang}**\n"
        f"⚜️ Titre : *{titre}*\n\n"
        f"\"C'est pas faux, votre situation.\""
    )
    await update.message.reply_text(text, parse_mode="Markdown")

async def classement_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    joueurs = get_classement()
    if not joueurs:
        await update.message.reply_text("Le royaume est vide. Comme la tête de Perceval.")
        return
    
    lines = ["🏆 **Tableau d'Honneur du Roi** 🏆\n"]
    emojis = ["🥇", "🥈", "🥉", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣", "🔟"]
    
    for i, j in enumerate(joueurs[:10]):
        titre = get_titre(i+1, j["solde"], config.CAPITAL_INITIAL)
        emoji = emojis[i] if i < len(emojis) else "•"
        lines.append(f"{emoji} **{j['username']}** — {j['solde']} 💰 ({titre})")
    
    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")

async def marches(update: Update, context: ContextTypes.DEFAULT_TYPE):
    marches = get_marches_ouverts()
    if not marches:
        await update.message.reply_text("Aucune prophétie en cours. Le royaume s'ennuie.")
        return
    
    for m in marches:
        text = (
            f"📜 **Prophétie #{m['id']} : {m['titre']}**\n\n"
            f"🟢 **A** ({m['issue_a']}) : Cote {m['cote_a']}\n"
            f"🔴 **B** ({m['issue_b']}) : Cote {m['cote_b']}\n"
            f"⚪ **Nul** : Cote {m['cote_nul']}\n\n"
            f"📖 Source de vérité : {m['source_verite']}\n"
            f"Pour parier : `/parier {m['id']}`"
        )
        await update.message.reply_text(text, parse_mode="Markdown")

async def mesparis(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    paris = get_paris_actifs(user.id)
    if not paris:
        await update.message.reply_text("Vous n'avez aucune prophétie en cours. Même pas peur ?")
        return
    
    lines = ["🎫 **Vos parchemins de prophétie** :\n"]
    for p in paris:
        gain_pot = calculer_gain(p["montant"], p["cote"])
        lines.append(
            f"• *{p['marche_titre']}*\n"
            f"  Issue : {p['issue'].upper()} | Mise : {p['montant']} 💰\n"
            f"  Cote : {p['cote']} | Gain potentiel : {gain_pot} 💰\n"
        )
    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")

# ========== PARIER (Conversation) ==========
async def parier_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    args = context.args
    if args and args[0].isdigit():
        marche_id = int(args[0])
        return await parier_choix_issue(update, context, marche_id)
    
    marches = get_marches_ouverts()
    if not marches:
        await update.message.reply_text("Rien sur quoi parier. Allez boire un coup à la taverne.")
        return ConversationHandler.END
    
    keyboard = [[InlineKeyboardButton(f"#{m['id']} : {m['titre']}", callback_data=f"parier_{m['id']}")] for m in marches]
    reply = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text("Choisissez votre prophétie, Sire :", reply_markup=reply)
    return PARIER_CHOIX

async def parier_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    marche_id = int(query.data.split("_")[1])
    context.user_data["parier_marche"] = marche_id
    return await parier_choix_issue(update, context, marche_id)

async def parier_choix_issue(update, context, marche_id):
    marche = get_marche(marche_id)
    if not marche or marche["statut"] != "OUVERT":
        await update.effective_message.reply_text("Cette prophétie est close. Trop tard.")
        return ConversationHandler.END
    
    context.user_data["parier_marche"] = marche_id
    keyboard = [
        [InlineKeyboardButton(f"A - {marche['issue_a']} (cote {marche['cote_a']})", callback_data="issue_a")],
        [InlineKeyboardButton(f"B - {marche['issue_b']} (cote {marche['cote_b']})", callback_data="issue_b")],
        [InlineKeyboardButton(f"Nul (cote {marche['cote_nul']})", callback_data="issue_nul")],
    ]
    await update.effective_message.reply_text("Quelle issue prédisez-vous ?", reply_markup=InlineKeyboardMarkup(keyboard))
    return PARIER_MONTANT

async def parier_issue_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    issue = query.data.replace("issue_", "")
    context.user_data["parier_issue"] = issue
    await query.edit_message_text("Combien de Sous voulez-vous risquer ? (envoyez un nombre)")
    return PARIER_MONTANT

async def parier_montant(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        montant = int(update.message.text)
    except ValueError:
        await update.message.reply_text("C'est un nombre, Sire. Même le Bouffon sait compter.")
        return PARIER_MONTANT
    
    user = update.effective_user
    marche_id = context.user_data.get("parier_marche")
    issue = context.user_data.get("parier_issue")
    
    if not marche_id or not issue:
        await update.message.reply_text("Quelque chose a mal tourné. C'est pas faux.")
        return ConversationHandler.END
    
    success, msg = enregistrer_paris(user.id, marche_id, issue, montant)
    if not success:
        await update.message.reply_text(f"❌ {msg}")
        return ConversationHandler.END
    
    marche = get_marche(marche_id)
    gain_pot = calculer_gain(montant, marche[f"cote_{issue}"])
    
    text = (
        f"🎫 **Prophétie enregistrée !**\n\n"
        f"Marché : {marche['titre']}\n"
        f"Issue : {issue.upper()}\n"
        f"Mise : {montant} 💰\n"
        f"Gain potentiel : {gain_pot} 💰\n\n"
    )
    if msg:  # Alerte whale
        text += f"🔔 {msg}\n\n"
    text += "\"Que les dieux vous entendent. Ou pas.\""
    
    await update.message.reply_text(text, parse_mode="Markdown")
    return ConversationHandler.END

async def parier_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Prophétie annulée. Sage décision. Ou pas.")
    return ConversationHandler.END

# ========== CREER MARCHE (Conversation) ==========
async def creer_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Quel est le titre de votre prophétie ?\n(ex: 'PSG vs Bayern')")
    return CREER_TITRE

async def creer_titre(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["creer_titre"] = update.message.text
    await update.message.reply_text("Nom de la première issue (A) :")
    return CREER_ISSUE_A

async def creer_issue_a(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["creer_issue_a"] = update.message.text
    await update.message.reply_text("Nom de la deuxième issue (B) :")
    return CREER_ISSUE_B

async def creer_issue_b(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["creer_issue_b"] = update.message.text
    await update.message.reply_text("Cote pour A (ex: 2.5) :")
    return CREER_COTE_A

async def creer_cote_a(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        context.user_data["creer_cote_a"] = float(update.message.text)
    except ValueError:
        await update.message.reply_text("Un nombre, Sire. Pas une légende.")
        return CREER_COTE_A
    await update.message.reply_text("Cote pour B (ex: 2.8) :")
    return CREER_COTE_B

async def creer_cote_b(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        context.user_data["creer_cote_b"] = float(update.message.text)
    except ValueError:
        await update.message.reply_text("Un nombre. Même Perceval y arrive.")
        return CREER_COTE_B
    await update.message.reply_text("Cote pour le nul (ex: 3.2) :")
    return CREER_COTE_NUL

async def creer_cote_nul(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        context.user_data["creer_cote_nul"] = float(update.message.text)
    except ValueError:
        await update.message.reply_text("Un nombre. C'est pas compliqué.")
        return CREER_COTE_NUL
    await update.message.reply_text("Source de vérité ? (ex: 'L'Équipe', 'Wikipedia')")
    return CREER_SOURCE

async def creer_source(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    source = update.message.text
    data = context.user_data
    
    marche_id = creer_marche(
        data["creer_titre"],
        data["creer_issue_a"],
        data["creer_issue_b"],
        data["creer_cote_a"],
        data["creer_cote_b"],
        data["creer_cote_nul"],
        source,
        user.id
    )
    
    await update.message.reply_text(
        f"✅ Prophétie #{marche_id} créée !\n\n"
        f"*{data['creer_titre']}*\n"
        f"A ({data['creer_issue_a']}) : {data['creer_cote_a']}\n"
        f"B ({data['creer_issue_b']}) : {data['creer_cote_b']}\n"
        f"Nul : {data['creer_cote_nul']}\n\n"
        f"Source : {source}\n"
        f"\"Le peuple va parier. Ou dormir. C'est selon.\"",
        parse_mode="Markdown"
    )
    return ConversationHandler.END

async def creer_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Création annulée. Le royaume attendra.")
    return ConversationHandler.END

# ========== RESOUDRE (Admin) ==========
async def resoudre(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if user.id not in config.ADMINS:
        await update.message.reply_text("Vous n'êtes pas le Roi. Dégagez.")
        return
    
    args = context.args
    if len(args) < 2:
        await update.message.reply_text("Usage: /resoudre [id_marche] [a|b|nul]")
        return
    
    marche_id = int(args[0])
    resultat = args[1].lower()
    marche = get_marche(marche_id)
    
    if not marche:
        await update.message.reply_text("Prophétie inconnue.")
        return
    
    fermer_marche(marche_id, resultat)
    gagnants = resoudre_paris(marche_id, resultat)
    
    text = f"📜 Prophétie *{marche['titre']}* résolue sur **{resultat.upper()}**.\n\n"
    if gagnants:
        text += "🏆 Gagnants récompensés :\n"
        for g in gagnants:
            gain = calculer_gain(g["montant"], g["cote"])
            text += f"• Joueur {g['user_id']} : +{gain} 💰\n"
    else:
        text += "Personne n'a gagné. Le royaume pleure... ou rit."
    
    await update.message.reply_text(text, parse_mode="Markdown")

def main():
    init_db()
    app = Application.builder().token(config.TOKEN).build()
    
    # Conversation : Parier
    parier_conv = ConversationHandler(
        entry_points=[CommandHandler("parier", parier_start)],
        states={
            PARIER_CHOIX: [CallbackQueryHandler(parier_callback, pattern=r"^parier_\d+$")],
            PARIER_MONTANT: [
                CallbackQueryHandler(parier_issue_callback, pattern=r"^issue_"),
                MessageHandler(filters.TEXT & ~filters.COMMAND, parier_montant)
            ],
        },
        fallbacks=[CommandHandler("cancel", parier_cancel)],
    )
    
    # Conversation : Créer
    creer_conv = ConversationHandler(
        entry_points=[CommandHandler("creer", creer_start)],
        states={
            CREER_TITRE: [MessageHandler(filters.TEXT & ~filters.COMMAND, creer_titre)],
            CREER_ISSUE_A: [MessageHandler(filters.TEXT & ~filters.COMMAND, creer_issue_a)],
            CREER_ISSUE_B: [MessageHandler(filters.TEXT & ~filters.COMMAND, creer_issue_b)],
            CREER_COTE_A: [MessageHandler(filters.TEXT & ~filters.COMMAND, creer_cote_a)],
            CREER_COTE_B: [MessageHandler(filters.TEXT & ~filters.COMMAND, creer_cote_b)],
            CREER_COTE_NUL: [MessageHandler(filters.TEXT & ~filters.COMMAND, creer_cote_nul)],
            CREER_SOURCE: [MessageHandler(filters.TEXT & ~filters.COMMAND, creer_source)],
        },
        fallbacks=[CommandHandler("cancel", creer_cancel)],
    )
    
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("profil", profil))
    app.add_handler(CommandHandler("classement", classement_cmd))
    app.add_handler(CommandHandler("marches", marches))
    app.add_handler(CommandHandler("mesparis", mesparis))
    app.add_handler(CommandHandler("resoudre", resoudre))
    app.add_handler(parier_conv)
    app.add_handler(creer_conv)

    start_scheduler()
    
    print("⚔️ Le Chroniqueur Royal est en ligne...")
    app.run_polling()

if __name__ == "__main__":
    main()