# database.py
import sqlite3
import datetime
from contextlib import contextmanager

DB_NAME = "royaume.db"

@contextmanager
def get_db():
    conn = sqlite3.connect(DB_NAME, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()

def init_db():
    with get_db() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS joueurs (
                user_id INTEGER PRIMARY KEY,
                username TEXT UNIQUE,
                solde INTEGER DEFAULT 10000,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_aumone DATE
            );
            
            CREATE TABLE IF NOT EXISTS marches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                titre TEXT NOT NULL,
                cote_a REAL,
                cote_b REAL,
                cote_nul REAL,
                issue_a TEXT,
                issue_b TEXT,
                source_verite TEXT,
                statut TEXT DEFAULT 'OUVERT',
                created_by INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                resolved_at TIMESTAMP,
                resultat TEXT,
                external_id TEXT,
                external_source TEXT
            );
            
            CREATE TABLE IF NOT EXISTS paris (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                marche_id INTEGER,
                issue TEXT,
                montant INTEGER,
                cote REAL,
                statut TEXT DEFAULT 'ACTIF',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        
        try:
            db.execute("ALTER TABLE marches ADD COLUMN external_id TEXT")
        except sqlite3.OperationalError:
            pass
        try:
            db.execute("ALTER TABLE marches ADD COLUMN external_source TEXT")
        except sqlite3.OperationalError:
            pass

def get_or_create_joueur(user_id, username):
    with get_db() as db:
        cur = db.execute("SELECT * FROM joueurs WHERE user_id = ?", (user_id,))
        row = cur.fetchone()
        if not row:
            try:
                db.execute("INSERT INTO joueurs (user_id, username, solde) VALUES (?, ?, ?)",
                          (user_id, username, 10000))
            except sqlite3.IntegrityError:
                pass
            cur = db.execute("SELECT * FROM joueurs WHERE username = ?", (username,))
            row = cur.fetchone()
        return dict(row) if row else None

def get_joueur_by_id(user_id):
    with get_db() as db:
        cur = db.execute("SELECT * FROM joueurs WHERE user_id = ?", (user_id,))
        row = cur.fetchone()
        return dict(row) if row else None

def update_solde(user_id, nouveau_solde):
    with get_db() as db:
        db.execute("UPDATE joueurs SET solde = ? WHERE user_id = ?", (nouveau_solde, user_id))

def get_solde(user_id):
    with get_db() as db:
        cur = db.execute("SELECT solde FROM joueurs WHERE user_id = ?", (user_id,))
        row = cur.fetchone()
        return row["solde"] if row else 0

def creer_marche(titre, issue_a, issue_b, cote_a, cote_b, cote_nul, source_verite, created_by, external_id=None, external_source=None):
    with get_db() as db:
        cur = db.execute("""
            INSERT INTO marches (titre, issue_a, issue_b, cote_a, cote_b, cote_nul, source_verite, created_by, external_id, external_source)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (titre, issue_a, issue_b, cote_a, cote_b, cote_nul, source_verite, created_by, external_id, external_source))
        return cur.lastrowid

def get_marches_ouverts():
    with get_db() as db:
        cur = db.execute("SELECT * FROM marches WHERE statut = 'OUVERT' ORDER BY created_at DESC")
        return [dict(r) for r in cur.fetchall()]

def get_marche(marche_id):
    with get_db() as db:
        cur = db.execute("SELECT * FROM marches WHERE id = ?", (marche_id,))
        row = cur.fetchone()
        return dict(row) if row else None

def get_marche_by_external(external_id, source):
    with get_db() as db:
        cur = db.execute("SELECT id FROM marches WHERE external_id = ? AND external_source = ?", (external_id, source))
        row = cur.fetchone()
        return row["id"] if row else None

def placer_paris(user_id, marche_id, issue, montant, cote):
    with get_db() as db:
        cur = db.execute("""
            INSERT INTO paris (user_id, marche_id, issue, montant, cote)
            VALUES (?, ?, ?, ?, ?)
        """, (user_id, marche_id, issue, montant, cote))
        return cur.lastrowid

def get_paris_actifs(user_id):
    with get_db() as db:
        cur = db.execute("""
            SELECT p.*, m.titre as marche_titre, m.statut as marche_statut
            FROM paris p JOIN marches m ON p.marche_id = m.id
            WHERE p.user_id = ? AND p.statut = 'ACTIF'
        """, (user_id,))
        return [dict(r) for r in cur.fetchall()]

def get_paris_termines(user_id):
    with get_db() as db:
        cur = db.execute("""
            SELECT p.*, m.titre as marche_titre, m.resultat
            FROM paris p JOIN marches m ON p.marche_id = m.id
            WHERE p.user_id = ? AND p.statut != 'ACTIF'
            ORDER BY p.created_at DESC LIMIT 20
        """, (user_id,))
        return [dict(r) for r in cur.fetchall()]

def get_classement():
    with get_db() as db:
        cur = db.execute("""
            SELECT user_id, username, solde 
            FROM joueurs ORDER BY solde DESC
        """)
        return [dict(r) for r in cur.fetchall()]

def fermer_marche(marche_id, resultat):
    with get_db() as db:
        db.execute("UPDATE marches SET statut = 'RESOLU', resultat = ?, resolved_at = CURRENT_TIMESTAMP WHERE id = ?",
                  (resultat, marche_id))

def resoudre_paris(marche_id, resultat):
    with get_db() as db:
        db.execute("UPDATE paris SET statut = 'GAGNE' WHERE marche_id = ? AND issue = ?", (marche_id, resultat))
        db.execute("UPDATE paris SET statut = 'PERDU' WHERE marche_id = ? AND issue != ? AND statut = 'ACTIF'", (marche_id, resultat))
        
        cur = db.execute("SELECT user_id, montant, cote FROM paris WHERE marche_id = ? AND statut = 'GAGNE'", (marche_id,))
        gagnants = [dict(r) for r in cur.fetchall()]
        
        for g in gagnants:
            gain = int(g["montant"] * g["cote"])
            db.execute("UPDATE joueurs SET solde = solde + ? WHERE user_id = ?", (gain, g["user_id"]))
        
        return gagnants

def check_aumone(user_id):
    today = datetime.date.today().isoformat()
    with get_db() as db:
        cur = db.execute("SELECT solde, last_aumone FROM joueurs WHERE user_id = ?", (user_id,))
        row = cur.fetchone()
        if not row:
            return False, 0
        solde, last = row["solde"], row["last_aumone"]
        if solde < 100 and last != today:
            db.execute("UPDATE joueurs SET solde = solde + 100, last_aumone = ? WHERE user_id = ?", (today, user_id))
            return True, 100
        return False, 0

def get_marches_ouverts_api():
    with get_db() as db:
        cur = db.execute("SELECT * FROM marches WHERE statut = 'OUVERT' AND external_id IS NOT NULL")
        return [dict(r) for r in cur.fetchall()]

def get_stats():
    with get_db() as db:
        nb_joueurs = db.execute("SELECT COUNT(*) as c FROM joueurs").fetchone()["c"]
        nb_marches = db.execute("SELECT COUNT(*) as c FROM marches WHERE statut = 'OUVERT'").fetchone()["c"]
        nb_paris = db.execute("SELECT COUNT(*) as c FROM paris").fetchone()["c"]
        return {"joueurs": nb_joueurs, "marches": nb_marches, "paris": nb_paris}