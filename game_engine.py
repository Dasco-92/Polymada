# game_engine.py
from database import get_solde, update_solde, placer_paris, get_marche, check_aumone
from medieval_text import alerte_whale
from config import SEUIL_ALERTE_WHALE

def verifier_aumone(user_id):
    donne, montant = check_aumone(user_id)
    return donne, montant

def calculer_gain(mise, cote):
    return int(mise * cote)

def peut_parier(user_id, montant):
    solde = get_solde(user_id)
    return solde >= montant and montant > 0, solde

def est_whale(montant, solde):
    return montant >= solde * SEUIL_ALERTE_WHALE

def enregistrer_paris(user_id, marche_id, issue, montant):
    marche = get_marche(marche_id)
    if not marche or marche["statut"] != "OUVERT":
        return False, "Ce marché est fermé, Sire."
    
    cote = marche.get(f"cote_{issue}", 0)
    if cote == 0:
        return False, "Cette issue n'existe pas, même pas en rêve."
    
    peut, solde = peut_parier(user_id, montant)
    if not peut:
        return False, f"Vous n'avez que {solde} Sous. C'est la misère."
    
    nouveau_solde = solde - montant
    update_solde(user_id, nouveau_solde)
    placer_paris(user_id, marche_id, issue, montant, cote)
    
    alerte = None
    if est_whale(montant, solde):
        alerte = alerte_whale("Un Seigneur", montant, marche["titre"])
    
    return True, alerte