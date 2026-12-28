"""
Scraper per i regolatori privacy europei (attualmente EDPB, EDPS e CNIL — vedi
sotto per gli enti valutati e scartati): i contenuti non italiani vengono
tradotti automaticamente prima del salvataggio.
"""
import os
import sys
import hashlib
from datetime import datetime

import feedparser
import pandas as pd
from bs4 import BeautifulSoup

_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from utils.logger_config import setup_logger
from utils.traduzione import traduci_in_italiano

logger = setup_logger(__name__)

# Feed RSS degli enti regolatori europei sulla privacy.
#
# AEPD (Spagna) e ICO (Regno Unito) sono stati rimossi il 2026-08-29: nessun
# feed RSS attivo trovato dopo verifica diretta. AEPD ha un solo feed live
# (https://www.aepd.es/press-releases/feed.xml) ma è abbandonato, fermo al
# 2020. ICO dichiara sulla propria pagina ufficiale (ico.org.uk/global/rss-feeds/)
# che il feed news è "currently unavailable" dopo un redesign del sito; tutti
# gli endpoint provati (news-and-blogs, decision-notices, enforcement, rss.xml)
# restituiscono HTML o 404 al posto di XML. Riprovare periodicamente, o valutare
# scraping HTML della pagina notizie se questi enti diventano prioritari.
#
# EDPS aggiunto il 2026-12-24: il feed ora risponde a /feed/news_en.
FONTI_RSS: dict[str, tuple[str, str]] = {  # ente: (url, lingua)
    "EDPB (Unione Europea)": ("https://www.edpb.europa.eu/feed/news_en", "en"),
    "EDPS (Unione Europea)": ("https://www.edps.europa.eu/feed/news_en", "en"),
    "CNIL (Francia)":        ("https://www.cnil.fr/fr/rss.xml", "fr"),
}


def pulisci_html(testo_sporco: str) -> str:
    """Rimuove tag HTML dal testo RSS."""
    if not testo_sporco:
        return ""
    return BeautifulSoup(testo_sporco, "html.parser").text.strip()


def caccia_rss_istituzionali() -> pd.DataFrame:
    """Scarica e traduce le ultime notizie dagli RSS dei regolatori europei."""
    logger.info("Avvio RSS scraper europeo (%d fonti)", len(FONTI_RSS))
    notizie = []

    for ente, (url, lingua) in FONTI_RSS.items():
        logger.info("Connessione a: %s", ente)
        try:
            feed = feedparser.parse(url)
            if not feed.entries:
                logger.warning("Nessuna notizia da %s: feed vuoto o indirizzo cambiato (%s)", ente, url)
                continue

            for notizia in feed.entries[:5]:
                titolo_orig = pulisci_html(notizia.get('title', ''))
                sommario_orig = pulisci_html(
                    notizia.get('summary', notizia.get('description', ''))
                )
                link = notizia.get('link', '')
                data_raw = notizia.get('published', notizia.get('updated', ''))

                titolo_ita = traduci_in_italiano(titolo_orig, lingua)
                sommario_ita = traduci_in_italiano(sommario_orig, lingua)

                testo_completo = f"{titolo_ita} {sommario_ita}"
                hash_contenuto = hashlib.sha256(testo_completo.encode('utf-8')).hexdigest()

                notizie.append({
                    # Schema unificato (allineato a gnews, gpdp, ong)
                    'id_univoco':         hash_contenuto,
                    'fonte':              'rss_eu',
                    'data_pubblicazione': data_raw,
                    'data_scraping':      datetime.now().isoformat(),
                    'titolo':             titolo_ita,
                    'url':                link,
                    'tipo_contenuto':     'comunicato_istituzionale',
                    'lingua':             'it',
                    'testo_completo':     testo_completo,
                    'hash_contenuto':     hash_contenuto,
                    # Campi aggiuntivi specifici RSS EU
                    'ente_origine':       ente,
                    'titolo_originale':   titolo_orig,
                    'sommario_italiano':  sommario_ita,
                    'testo_originale':    f"{titolo_orig} {sommario_orig}".strip(),
                })
                logger.debug("Trovata: %s", titolo_orig[:60])

        except Exception as e:
            logger.error("Errore su %s: %s", ente, e)

    df = pd.DataFrame(notizie)
    logger.info("Totale: %d notizie scaricate e tradotte", len(df))
    return df


if __name__ == "__main__":
    df_europa = caccia_rss_istituzionali()

    if not df_europa.empty:
        cartella_script = os.path.dirname(os.path.abspath(__file__))
        cartella_raw = os.path.join(cartella_script, '..', 'data', 'raw')
        os.makedirs(cartella_raw, exist_ok=True)

        percorso_salvataggio = os.path.join(cartella_raw, 'rss_eu_sample.csv')

        if os.path.exists(percorso_salvataggio):
            df_esistente = pd.read_csv(percorso_salvataggio)
            df_unito = pd.concat([df_esistente, df_europa], ignore_index=True)
            df_finale = df_unito.drop_duplicates(subset=['hash_contenuto'], keep='last')
        else:
            df_finale = df_europa

        df_finale.to_csv(percorso_salvataggio, index=False)
        logger.info("Dati salvati in: %s (%d record totali)", percorso_salvataggio, len(df_finale))
