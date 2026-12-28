"""
Scraper per l'API GNews: articoli in italiano su privacy, intelligenza
artificiale e diritti digitali. È l'unica fonte che richiede una chiave
(GNEWS_API_KEY): se manca viene saltata, senza fermare la raccolta.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import requests

from scrapers.comune import TIMEOUT, documento, salva
from utils.logger_config import setup_logger

logger = setup_logger(__name__)

# Configurazione della query usata da scraper_gnews.py per interrogare l'API GNews.
DEFAULT_QUERY = '"Garante Privacy" OR "intelligenza artificiale" OR "riconoscimento facciale" OR "diritti digitali"'
GNEWS_URL = "https://gnews.io/api/v4/search"


def scarica_gnews(chiave: str, massimo: int = 15) -> list[dict]:
    try:
        risposta = requests.get(GNEWS_URL, timeout=TIMEOUT, params={
            "q": DEFAULT_QUERY, "lang": "it", "country": "it", "max": massimo, "apikey": chiave})
    except requests.RequestException as e:
        # Solo il tipo: il messaggio completo contiene l'indirizzo, e quindi la chiave.
        logger.error("GNews non raggiungibile: %s", type(e).__name__)
        return []
    if not risposta.ok:
        logger.error("GNews ha risposto %d (401/403: chiave non valida o limite superato)", risposta.status_code)
        return []
    return [
        documento("gnews", "notizia", a.get("title", ""), f"{a.get('title', '')} {a.get('description', '')}",
                  a.get("url", ""), a.get("publishedAt", "").split("T")[0],
                  fonte_articolo=a.get("source", {}).get("name", ""))
        for a in risposta.json().get("articles", [])
    ]


if __name__ == "__main__":
    chiave = os.getenv("GNEWS_API_KEY")
    if chiave:
        salva(scarica_gnews(chiave), "gnews")
    else:
        logger.warning("GNEWS_API_KEY non impostata: GNews saltata.")
