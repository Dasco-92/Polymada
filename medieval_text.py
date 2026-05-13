# medieval_text.py
import random

TITRES = {
    "top": ["Le Grand Prophète", "L'Oracle aux Yeux de Lynx", "Le Favori des Dieux"],
    "mid": ["Le Chevalier Prudent", "Le Tavernier Chanceux", "L'Écuyer Maladroit"],
    "low": ["Le Bouffon du Village", "Le Paysan Perdu", "L'Âne du Royaume"],
    "remontada": ["La Rédemption du Paysan", "Le Phénix des Brumes", "Celui-qui-Revient"]
}

SALUTATIONS = [
    "Bonjour, Sire. Ou pas. Ça dépend.",
    "Ah, vous voilà. On en a gros, aujourd'hui.",
    "Bienvenue à la Cour. Essayez de pas tout perdre tout de suite.",
    "C'est pas faux, votre présence.",
]

INSULTES_PERTE = [
    "Vous avez perdu. C'est pas une honte... enfin si, un peu.",
    "Les dieux vous ont abandonné. Comme tout le monde, finalement.",
    "C'est tragique. Ou pas. C'est la vie, Sire.",
    "Vous pariez comme Perceval combat : avec enthousiasme et zéro résultat.",
    "Le Bouffon du Village vous salue. Ah non, c'est vous.",
]

FELICITATIONS_GAIN = [
    "Vous avez gagné ! Le Roi est impressionné. Ou il s'en fout, c'est selon.",
    "Les dieux vous sourient. Profitez-en, ça durera pas.",
    "C'est pas faux, ce coup de chance.",
    "Vous êtes un génie, Sire. Ou un sorcier. Dans ce royaume, c'est pareil.",
]

ALERTES_WHALE = [
    "🚨 ALERTE SEIGNEUR ! {nom} vient de vider {montant} Sous sur '{marché}'. C'est du gros.",
    "🏰 {nom} a mis {montant} Sous en jeu ! Le coffre du château tremble.",
    "🔮 {nom} est soit un prophète, soit un fou. Il a mis {montant} Sous sur '{marché}'.",
]

AUMONE = [
    "Le Roi prend pitié. Voici {montant} Sous. Ne le décevez pas.",
    "Une aumône de {montant} Sous ! C'est la charité, pas un investissement.",
    "Vous êtes ruiné. Le Roi vous donne {montant} Sous. Allez, remonte sur ton âne.",
]

def get_titre(rang, solde, capital_initial):
    ratio = solde / capital_initial
    if rang == 1:
        return TITRES["top"][0]
    if ratio < 0.05:
        return random.choice(TITRES["low"])
    if ratio > 2.0:
        return random.choice(TITRES["remontada"])
    return random.choice(TITRES["mid"])

def salutation():
    return random.choice(SALUTATIONS)

def felicitation():
    return random.choice(FELICITATIONS_GAIN)

def insulte():
    return random.choice(INSULTES_PERTE)

def alerte_whale(nom, montant, marche):
    return random.choice(ALERTES_WHALE).format(nom=nom, montant=montant, marche=marche)

def aumone(montant):
    return random.choice(AUMONE).format(montant=montant)