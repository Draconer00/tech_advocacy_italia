"""
Scraper per la Gazzetta Ufficiale della Repubblica Italiana — feed RSS
ufficiali per serie, verificati live il 2026-08-29.

Serie monitorate (rilevanti per il perimetro del progetto: privacy, AI
governance, diritti digitali):
  SG — Serie Generale (leggi, decreti; volume alto e tutte le materie,
       per questo filtrata con PAROLE_DIGITALE_STRETTE)
  S1 — Corte Costituzionale (sentenze; perimetro già ristretto, non filtrata)
  S2 — Unione Europea (recepimenti e atti UE pubblicati in GU; perimetro
       già ristretto, non filtrata)

Serie escluse perché fuori perimetro del progetto: S3 (Regioni), S4
(Concorsi ed Esami), S5 (Contratti pubblici), P2 (Parte II — annunci e
avvisi amministrativi).

Nota sull'URL: il sito espone i link RSS come percorsi relativi
(es. "rss/SG") nella sezione "Ultime Gazzette pubblicate" della homepage;
quel percorso relativo NON risolve se chiamato direttamente (redirige a una
pagina d'errore). L'URL assoluto sotto è stato verificato con una richiesta
live che ha restituito RSS 2.0 valido con il sommario del giorno corrente.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scrapers.comune import (PAROLE_DIGITALE_STRETTE, contiene, data_voce, documento, leggi_voce, pulisci_html,
                             salva, scarica_feed)
from utils.logger_config import setup_logger

logger = setup_logger(__name__)

FONTI_GU: dict[str, str] = {
    "Serie Generale":       "https://www.gazzettaufficiale.it/rss/SG",
    "Corte Costituzionale": "https://www.gazzettaufficiale.it/rss/S1",
    "Unione Europea":       "https://www.gazzettaufficiale.it/rss/S2",
}

# Serie a perimetro già ristretto: nessun filtro di rilevanza aggiuntivo.
SERIE_NON_FILTRATE = frozenset({"Corte Costituzionale", "Unione Europea"})


def scarica_gazzetta_ufficiale() -> list[dict]:
    atti = []
    for serie, voci in scarica_feed(FONTI_GU).items():
        prima = len(atti)
        for voce in voci:
            titolo, sommario = leggi_voce(voce)
            if voce.get("content"):
                sommario = pulisci_html(voce["content"][0].get("value", ""))
            testo = f"{titolo} {sommario}".strip()
            if titolo and (serie in SERIE_NON_FILTRATE or contiene(testo, PAROLE_DIGITALE_STRETTE)):
                atti.append(documento("gazzetta_ufficiale", "atto_normativo", titolo, testo, voce.get("link", ""),
                                      data_voce(voce), serie=serie))
        logger.info("%s: %d rilevanti su %d esaminati", serie, len(atti) - prima, len(voci))
    return atti


if __name__ == "__main__":
    salva(scarica_gazzetta_ufficiale(), "gazzetta_ufficiale")
