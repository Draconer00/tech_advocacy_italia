"""
Scraper per i regolatori privacy europei: le notizie vengono tradotte in
italiano, conservando accanto titolo e testo originali.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scrapers.comune import data_voce, documento, leggi_voce, salva, scarica_feed
from utils.traduzione import traduci_in_italiano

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


def scarica_rss_eu() -> list[dict]:
    notizie = []
    for ente, voci in scarica_feed({ente: url for ente, (url, _) in FONTI_RSS.items()}).items():
        lingua = FONTI_RSS[ente][1]
        for voce in voci[:5]:
            titolo_orig, sommario_orig = leggi_voce(voce)
            titolo, sommario = (traduci_in_italiano(t, lingua) for t in (titolo_orig, sommario_orig))
            notizie.append(documento(
                "rss_eu", "comunicato_istituzionale", titolo, f"{titolo} {sommario}", voce.get("link", ""),
                data_voce(voce), ente_origine=ente, titolo_originale=titolo_orig, sommario_italiano=sommario,
                testo_originale=f"{titolo_orig} {sommario_orig}".strip()))
    return notizie


if __name__ == "__main__":
    salva(scarica_rss_eu(), "rss_eu")
