# scheduler.py
from apscheduler.schedulers.background import BackgroundScheduler
from api_fetcher import auto_create_markets, auto_resolve_markets

scheduler = BackgroundScheduler()

def start_scheduler():
    # Crée les matchs du jour toutes les 2 heures
    scheduler.add_job(auto_create_markets, 'interval', hours=2, id='fetch_matches')
    
    # Résout les matchs terminés toutes les 30 minutes
    scheduler.add_job(auto_resolve_markets, 'interval', minutes=30, id='resolve_matches')
    
    scheduler.start()
    print("⏰ Le Chroniqueur Automatique est en marche...")