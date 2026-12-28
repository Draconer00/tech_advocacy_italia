"""
Scraper per le principali testate tech italiane: dai feed RSS tiene solo gli
articoli su privacy, AI e diritti digitali, scelti per parole chiave.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scrapers.comune import contiene, data_voce, documento, leggi_voce, salva, scarica_feed
from utils.logger_config import setup_logger

logger = setup_logger(__name__)

FONTI_TECH_NEWS: dict[str, str] = {
    # Wired Italia tolta il 2026-12-24: il feed è fermo a luglio 2026.
    # Le testate tolte il 2026-12-28 sono in nlp/rilevanza.py (FONTI_ESCLUSE).
    "Agenda Digitale":  "https://www.agendadigitale.eu/feed/",
    "Cybersecurity360": "https://www.cybersecurity360.it/feed/",
}

# Senza almeno una di queste parole l'articolo è scartato (hardware, gaming,
# consumer tech). Usate anche da scraper_feeds.py per i feed italiani.
KEYWORD_RILEVANZA: frozenset[str] = frozenset({
    "privacy", "gdpr", "dati personali", "trattamento dati",
    "intelligenza artificiale", "ai act", "algoritmo", "machine learning",
    "sorveglianza", "riconoscimento facciale", "biometrico",
    "cybersecurity", "sicurezza informatica", "ransomware", "data breach",
    "nis2", "regolamento", "normativa", "direttiva",
    "diritti digitali", "libertà digitale", "censura", "agcom",
    "sanzion", "data protection",
    "fake news", "disinformazione", "moderazione contenuti",
    "open source", "trasparenza algoritmica",
})
# A parola intera: come parti di parola danno falsi positivi ("multa" in "simultanea").
_RE_RILEVANTE = re.compile(
    r"\b(?:dsa|dma|bias|garante|mult[ae]|spyware|malware|malevol[aei]|phishing|smishing|hacker|sfruttamento attivo"
    r"|minacci[ae] cyber|attacc(?:o|hi) informatic[oi]|chatbot|deepfake|crittografia|videosorveglianza"
    r"|biometri(?:a|che|ci|ca))\b", re.I)


def e_rilevante_it(testo: str) -> bool:
    return contiene(testo, KEYWORD_RILEVANZA) or bool(_RE_RILEVANTE.search(testo))


def scarica_tech_news() -> list[dict]:
    documenti = []
    for testata, voci in scarica_feed(FONTI_TECH_NEWS).items():
        esaminati, prima = voci[:20], len(documenti)
        for voce in esaminati:
            titolo, sommario = leggi_voce(voce)
            testo = f"{titolo} {sommario}".strip()
            if titolo and e_rilevante_it(testo):
                documenti.append(documento("tech_news", "articolo", titolo, testo, voce.get("link", ""),
                                           data_voce(voce), nome_testata=testata))
        logger.info("%s: %d rilevanti su %d esaminati", testata, len(documenti) - prima, len(esaminati))
    return documenti


if __name__ == "__main__":
    salva(scarica_tech_news(), "tech_news")
