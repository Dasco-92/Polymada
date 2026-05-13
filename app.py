# app.py
import os
import random
from flask import Flask, request, jsonify, session, send_from_directory
from flask_session import Session

import config
from database import init_db, get_or_create_joueur, get_joueur_by_id, creer_marche, get_marches_ouverts
from database import get_marche, placer_paris, get_paris_actifs, get_paris_termines, get_classement
from database import fermer_marche, resoudre_paris, check_aumone, get_stats
from game_engine import verifier_aumone, enregistrer_paris, calculer_gain
from medieval_text import salutation, felicitation, insulte, aumone, get_titre, alerte_whale
from api_fetcher import auto_create_markets, auto_resolve_markets
from scheduler import start_scheduler

app = Flask(__name__, static_folder='static')
app.secret_key = os.urandom(24)
app.config['SESSION_TYPE'] = 'filesystem'
Session(app)

# Init
init_db()
start_scheduler()

# ========== AUTH ==========
@app.route('/api/auth', methods=['POST'])
def auth():
    data = request.json
    username = data.get('username', '').strip()
    if not username or len(username) < 2:
        return jsonify({"error": "Nom trop court, Sire."}), 400
    
    user_id = hash(username) % (10**9)
    joueur = get_or_create_joueur(user_id, username)
    
    donne, montant = verifier_aumone(user_id)
    msg = ""
    if donne:
        msg = aumone(montant)
    
    session['user_id'] = user_id
    session['username'] = username
    
    return jsonify({
        "success": True,
        "user_id": user_id,
        "username": username,
        "solde": joueur['solde'],
        "message": salutation(),
        "aumone": msg
    })

@app.route('/api/me')
def me():
    uid = session.get('user_id')
    if not uid:
        return jsonify({"error": "Non connecté."}), 401
    j = get_joueur_by_id(uid)
    if not j:
        return jsonify({"error": "Joueur introuvable."}), 404
    return jsonify({
        "user_id": uid,
        "username": j['username'],
        "solde": j['solde']
    })

@app.route('/api/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({"success": True})

# ========== MARCHES ==========
@app.route('/api/marches')
def api_marches():
    return jsonify(get_marches_ouverts())

@app.route('/api/marches', methods=['POST'])
def create_marche():
    uid = session.get('user_id')
    if not uid:
        return jsonify({"error": "Connectez-vous d'abord."}), 401
    
    data = request.json
    titre = data.get('titre', '').strip()
    issue_a = data.get('issue_a', '').strip()
    issue_b = data.get('issue_b', '').strip()
    cote_a = float(data.get('cote_a', 2.0))
    cote_b = float(data.get('cote_b', 2.0))
    cote_nul = float(data.get('cote_nul', 3.0))
    source = data.get('source_verite', 'Décret Royal').strip()
    
    if not all([titre, issue_a, issue_b]):
        return jsonify({"error": "Champs manquants."}), 400
    
    mid = creer_marche(titre, issue_a, issue_b, cote_a, cote_b, cote_nul, source, uid)
    return jsonify({
        "success": True,
        "marche_id": mid,
        "message": f"Prophétie #{mid} gravée dans le parchemin."
    })

# ========== PARIS ==========
@app.route('/api/parier', methods=['POST'])
def api_parier():
    uid = session.get('user_id')
    if not uid:
        return jsonify({"error": "Connectez-vous."}), 401
    
    data = request.json
    marche_id = data.get('marche_id')
    issue = data.get('issue')
    montant = int(data.get('montant', 0))
    
    if issue not in ('a', 'b', 'nul'):
        return jsonify({"error": "Issue invalide."}), 400
    
    success, msg = enregistrer_paris(uid, marche_id, issue, montant)
    if not success:
        return jsonify({"error": msg}), 400
    
    marche = get_marche(marche_id)
    cote = marche.get(f'cote_{issue}', 0)
    gain_pot = calculer_gain(montant, cote)
    
    return jsonify({
        "success": True,
        "alerte": msg,
        "gain_potentiel": gain_pot,
        "message": "Prophétie enregistrée. Que les dieux vous entendent."
    })

@app.route('/api/mesparis')
def api_mesparis():
    uid = session.get('user_id')
    if not uid:
        return jsonify({"error": "Connectez-vous."}), 401
    return jsonify({
        "actifs": get_paris_actifs(uid),
        "termines": get_paris_termines(uid)
    })

# ========== CLASSEMENT & STATS ==========
@app.route('/api/classement')
def api_classement():
    return jsonify(get_classement())

@app.route('/api/stats')
def api_stats():
    return jsonify(get_stats())

# ========== ADMIN ==========
@app.route('/api/resoudre', methods=['POST'])
def api_resoudre():
    data = request.json
    marche_id = data.get('marche_id')
    resultat = data.get('resultat')
    
    if resultat not in ('a', 'b', 'nul'):
        return jsonify({"error": "Résultat invalide."}), 400
    
    fermer_marche(marche_id, resultat)
    gagnants = resoudre_paris(marche_id, resultat)
    
    return jsonify({
        "success": True,
        "gagnants": len(gagnants),
        "message": f"Marché #{marche_id} résolu sur {resultat.upper()}."
    })

# ========== FRONTEND ==========
@app.route('/')
def index():
    return send_from_directory('static', 'index.html')

@app.route('/<path:path>')
def static_files(path):
    return send_from_directory('static', path)

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)