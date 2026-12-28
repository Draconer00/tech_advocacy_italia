"""
Scraper per AGCOM (Autorità per le Garanzie nelle Comunicazioni): delibere,
comunicati e consultazioni dal feed ufficiale, già in italiano.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scrapers.comune import data_voce, documento, leggi_voce, salva, scarica_feed

# Unico feed valido dalla migrazione a Drupal (2026-06): raccoglie tutte le
# sezioni. I vecchi feed per sezione (?format=feed&type=rss) danno 404.
FONTI_AGCOM = {"AGCOM": "https://www.agcom.it/rss.xml"}

# Il feed non dichiara la categoria: si ricava dal titolo, vince la prima.
_TIPI = {
    "delibera": "delibera", "determinazione": "determinazione", "comunicato": "comunicato_stampa",
    "consultazione": "consultazione", "sondaggio": "indagine", "osservatorio": "indagine", "indagine": "indagine",
}


def scarica_agcom() -> list[dict]:
    documenti = []
    for ente, voci in scarica_feed(FONTI_AGCOM).items():
        for voce in voci[:10]:
            titolo, sommario = leggi_voce(voce)
            if titolo:
                tipo = next((t for parola, t in _TIPI.items() if parola in titolo.lower()), "documento")
                documenti.append(documento("agcom", tipo, titolo, f"{titolo} {sommario}".strip(),
                                           voce.get("link", ""), data_voce(voce), ente_origine=ente))
    return documenti


if __name__ == "__main__":
    salva(scarica_agcom(), "agcom")
