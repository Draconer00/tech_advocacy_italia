"""
Scraper per le principali testate tech italiane: dai feed RSS tiene solo gli
articoli su privacy, AI e diritti digitali, scelti per parole chiave.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scrapers.comune import contiene, data_voce, documento, leggi_voce, salva, scarica_feed
from utils.logger_config import setup_logger

logger = setup_logger(__name__)

FONTI_TECH_NEWS: dict[str, str] = {
    # Wired Italia tolta il 2026-12-24: il feed è fermo a luglio 2026.
    "Punto Informatico":      "https://punto-informatico.it/feed/",
    "Agenda Digitale":        "https://www.agendadigitale.eu/feed/",
    "Corriere Comunicazioni": "https://www.corrierecomunicazioni.it/feed/",
    "Data Manager Online":    "https://datamanager.it/feed/",
    "Cybersecurity360":       "https://www.cybersecurity360.it/feed/",
    "Innovation Post":        "https://www.innovationpost.it/feed/",
    "StartupItalia":          "https://startupitalia.eu/feed",
}

# Senza almeno una di queste parole l'articolo è scartato (hardware, gaming,
# consumer tech). Usate anche da scraper_feeds.py per i feed italiani.
KEYWORD_RILEVANZA: frozenset[str] = frozenset({
    "privacy", "gdpr", "dati personali", "trattamento dati",
    "intelligenza artificiale", "ai act", "algoritmo", "machine learning",
    "sorveglianza", "riconoscimento facciale", "biometrico",
    "cybersecurity", "sicurezza informatica", "ransomware", "data breach",
    "dsa", "dma", "nis2", "regolamento", "normativa", "direttiva",
    "diritti digitali", "libertà digitale", "censura", "agcom",
    "garante", "sanzione", "multa", "data protection",
    "fake news", "disinformazione", "moderazione contenuti",
    "open source", "trasparenza algoritmica", "bias",
})


def scarica_tech_news() -> list[dict]:
    documenti = []
    for testata, voci in scarica_feed(FONTI_TECH_NEWS).items():
        esaminati, prima = voci[:20], len(documenti)
        for voce in esaminati:
            titolo, sommario = leggi_voce(voce)
            testo = f"{titolo} {sommario}".strip()
            if titolo and contiene(testo, KEYWORD_RILEVANZA):
                documenti.append(documento("tech_news", "articolo", titolo, testo, voce.get("link", ""),
                                           data_voce(voce), nome_testata=testata))
        logger.info("%s: %d rilevanti su %d esaminati", testata, len(documenti) - prima, len(esaminati))
    return documenti


if __name__ == "__main__":
    salva(scarica_tech_news(), "tech_news")
