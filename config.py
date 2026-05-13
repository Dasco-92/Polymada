# config.py
import os

TOKEN = os.getenv("BOT_TOKEN", "8637442996:AAEr6EJg4mx732Ey1fUt9MrvgKifZyjMguw")

# Économie du Royaume
CAPITAL_INITIAL = 10000
AUMONE_JOURNALIERE = 100
SEUIL_AUMONE = 100
SEUIL_ALERTE_WHALE = 0.20  # 20% du capital

# Cotes
COTE_MIN = 1.10
COTE_MAX = 10.00

# IDs admins (résolution manuelle des marchés perso)
ADMINS = []  # Ajoute les user_id Telegram