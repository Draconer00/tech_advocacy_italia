"""
Scraper per il Parlamento Europeo: comunicati stampa in italiano dai feed RSS,
filtrati per parole chiave.

L'Open Data API (data.europarl.europa.eu) è stata valutata e scartata il
2026-08-29: metà delle richieste identiche dava "404" dentro una risposta 200,
e nessun ordinamento restituiva in modo affidabile i documenti più recenti.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scrapers.comune import contiene, data_voce, documento, leggi_voce, salva, scarica_feed

# Indirizzi verificati il 2026-08-29.
FONTI_RSS_EP: dict[str, str] = {
    "EP Comunicati Stampa (Tutti)":     "https://www.europarl.europa.eu/rss/doc/press-releases/it.xml",
    "EP Comunicati Stampa Plenaria":    "https://www.europarl.europa.eu/rss/doc/press-releases-plenary/it.xml",
    "EP Comunicati Stampa Commissioni": "https://www.europarl.europa.eu/rss/doc/press-releases-committees/it.xml",
}

# Più larghe di PAROLE_DIGITALE_STRETTE: questi comunicati hanno già un perimetro legislativo.
PAROLE_DIGITALE: frozenset[str] = frozenset({
    "privacy", "dati", "intelligenza artificiale", "ai act", "dsa", "dma",
    "digitale", "cybersecurity", "algoritmo", "sorveglianza", "biometrico",
    "gdpr", "protezione dati", "piattaforme", "libertà", "diritti digitali",
    "nis2", "dora", "eidas", "sicurezza informatica",
})


def scarica_eu_parl() -> list[dict]:
    documenti = []
    for nome, voci in scarica_feed(FONTI_RSS_EP).items():
        # 30: il feed delle commissioni le copre tutte, serve margine prima del filtro.
        for voce in voci[:30]:
            titolo, sommario = leggi_voce(voce)
            testo = f"{titolo} {sommario}".strip()
            if titolo and contiene(testo, PAROLE_DIGITALE):
                documenti.append(documento("eu_parl", "notizia_parlamento", titolo, testo, voce.get("link", ""),
                                           data_voce(voce), sotto_fonte=nome))
    return documenti


if __name__ == "__main__":
    salva(scarica_eu_parl(), "eu_parl")
