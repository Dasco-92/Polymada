# api_fetcher.py
import requests
import random
from datetime import datetime
from database import creer_marche, get_marche_by_external, get_marches_ouverts_api, fermer_marche, resoudre_paris
from medieval_text import felicitation, insulte

THE_SPORTS_DB_KEY = "3"  # Clé publique gratuite

def generate_odds():
    """Génère des cotes crédibles : favori, outsider, nul"""
    cote_nul = round(random.uniform(2.80, 3.40), 2)
    cote_a = round(random.uniform(1.60, 2.60), 2)
    cote_b = round(random.uniform(2.00, 4.50), 2)
    return cote_a, cote_b, cote_nul

def fetch_today_matches():
    today = datetime.now().strftime("%Y-%m-%d")
    url = f"https://www.thesportsdb.com/api/v1/json/{THE_SPORTS_DB_KEY}/eventsday.php?d={today}&s=Soccer"
    
    try:
        resp = requests.get(url, timeout=10)
        data = resp.json()
        return data.get("events", []) or []
    except Exception as e:
        print(f"⚠️ Erreur API SportsDB: {e}")
        return []

def auto_create_markets():
    matches = fetch_today_matches()
    created = 0
    
    for match in matches:
        # On ne prend que les matchs majeurs (Ligue 1, Premier League, etc.)
        league = match.get("strLeague", "")
        if not any(x in league for x in ["France", "England", "Spain", "Italy", "Germany", "Champions League", "World Cup"]):
            continue
            
        event_id = match.get("idEvent")
        home = match.get("strHomeTeam", "Équipe A")
        away = match.get("strAwayTeam", "Équipe B")
        status = match.get("strStatus", "")
        
        # Déjà créé ?
        if get_marche_by_external(event_id, "sportsdb"):
            continue
        
        # On ignore si déjà terminé
        if status in ("Match Finished", "FT"):
            continue
        
        cote_a, cote_b, cote_nul = generate_odds()
        titre = f"⚽ {home} vs {away}"
        source = f"TheSportsDB — {league}"
        
        creer_marche(
            titre=titre,
            issue_a=f"Victoire {home}",
            issue_b=f"Victoire {away}",
            cote_a=cote_a,
            cote_b=cote_b,
            cote_nul=cote_nul,
            source_verite=source,
            created_by=0,  # 0 = Système
            external_id=event_id,
            external_source="sportsdb"
        )
        created += 1
        print(f"🆕 Marché créé : {titre}")
    
    return created

def fetch_match_result(event_id):
    url = f"https://www.thesportsdb.com/api/v1/json/{THE_SPORTS_DB_KEY}/lookupevent.php?id={event_id}"
    try:
        resp = requests.get(url, timeout=10)
        data = resp.json()
        events = data.get("events", [])
        if not events:
            return None
        match = events[0]
        status = match.get("strStatus", "")
        if status not in ("Match Finished", "FT"):
            return None
        
        home_score = int(match.get("intHomeScore", 0) or 0)
        away_score = int(match.get("intAwayScore", 0) or 0)
        
        if home_score > away_score:
            return "a"
        elif away_score > home_score:
            return "b"
        else:
            return "nul"
    except Exception as e:
        print(f"⚠️ Erreur résolution {event_id}: {e}")
        return None

def auto_resolve_markets():
    marches = get_marches_ouverts_api()
    resolved = 0
    
    for m in marches:
        resultat = fetch_match_result(m["external_id"])
        if resultat:
            fermer_marche(m["id"], resultat)
            gagnants = resoudre_paris(m["id"], resultat)
            resolved += 1
            print(f"✅ Résolu #{m['id']} {m['titre']} -> {resultat.upper()}")
    
    return resolved