"""
Scraper per la Corte di Giustizia dell'Unione Europea (CJEU): comunicati stampa
su sentenze e conclusioni degli avvocati generali.

Esiste un solo feed, in italiano, per tutte le materie del diritto UE
(verificato il 2026-08-29): si tengono solo i comunicati con termini specifici
del digitale. Il filtro guarda anche la descrizione, perché i titoli sono quasi
sempre il solo numero di causa. Il server risponde spesso 503: scarica_feed riprova.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scrapers.comune import (PAROLE_DIGITALE_STRETTE, contiene, data_voce, documento, leggi_voce, salva,
                             scarica_feed)

FONTI_CJEU = {"CJEU": "https://curia.europa.eu/site/rss.jsp?lang=it"}


def scarica_cjeu() -> list[dict]:
    documenti = []
    for voce in scarica_feed(FONTI_CJEU)["CJEU"]:
        titolo, sommario = leggi_voce(voce)
        testo = f"{titolo} {sommario}".strip()
        if titolo and contiene(testo, PAROLE_DIGITALE_STRETTE):
            documenti.append(documento("cjeu", "sentenza_comunicato", titolo, testo,
                                       voce.get("link", ""), data_voce(voce)))
    return documenti


if __name__ == "__main__":
    salva(scarica_cjeu(), "cjeu")
