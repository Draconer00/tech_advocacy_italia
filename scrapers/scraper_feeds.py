"""
Scraper generico guidato da data/utils/feeds.csv: aggiungere un blog, una
newsletter o un ente con feed RSS è una riga di CSV, non un nuovo file.

Ogni riga dichiara nome, url, tipo_fonte, trust_tier (1=istituzionale,
2=media/blog, 3=opinione), filtro_rilevanza, lingua, attivo e area. Il filtro si
applica al testo originale: solo ciò che è rilevante viene poi tradotto.
tipo_fonte e trust_tier arrivano fino alla dashboard, per separare fatti e opinioni.
"""
import csv
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scrapers.comune import DATA, data_voce, documento, leggi_voce, salva, scarica_feed
from scrapers.scraper_tech_news import e_rilevante_it
from utils.logger_config import setup_logger
from utils.traduzione import traduci_in_italiano

logger = setup_logger(__name__)

MAX_VOCI = 15

# Filtro per i feed non italiani, a parole intere sul testo originale (EN e DE).
_RE_RILEVANTE_ESTERO = re.compile(
    r"\b(privacy|gdpr|dsgvo|ai|ki|artificial intelligence|künstliche\w* intelligenz|algorithm\w*|chatbots?"
    r"|deepfakes?|surveillance|überwach\w*|spyware|staatstrojaner|facial recognition|gesichtserkennung"
    r"|biometri\w*|cybersecurity|ransomware|data breach\w*|datenpanne\w*|data brokers?|data protection"
    r"|datenschutz\w*|personal data|personenbezogen\w*|vorratsdaten\w*|encrypt\w*|verschlüssel\w*"
    r"|chatkontrolle|chat control|dsa|dma|digital rights|digital services act|digital markets act"
    r"|content moderation|disinformation|desinformation|censorship|zensur|net neutrality|netzneutralität"
    r"|open internet|digital omnibus)\b", re.I)


# Solo maiuscole, perché "ai" è una preposizione. Non vale per le testate tech, dove
# "AI" compare in quasi ogni annuncio di prodotto.
_RE_IA = re.compile(r"\b(?:AI|IA)\b")


def e_rilevante(testo: str, lingua: str) -> bool:
    if lingua == "it":
        return e_rilevante_it(testo) or bool(_RE_IA.search(testo))
    return bool(_RE_RILEVANTE_ESTERO.search(testo))


def _si(valore: str) -> bool:
    return valore.strip().lower() in ("si", "sì", "true", "1", "yes")


def carica_config() -> dict[str, dict]:
    with open(DATA / "utils" / "feeds.csv", encoding="utf-8") as f:
        return {r["nome"].strip(): r for r in csv.DictReader(f) if _si(r["attivo"])}


def scarica_feeds() -> list[dict]:
    config = carica_config()
    documenti = []
    for nome, voci in scarica_feed({nome: r["url"].strip() for nome, r in config.items()}).items():
        riga = config[nome]
        lingua, tipo = riga["lingua"].strip().lower(), riga["tipo_fonte"].strip()
        prima, scartati = len(documenti), 0
        for voce in voci[:MAX_VOCI]:
            titolo, sommario = leggi_voce(voce)
            if not titolo:
                continue
            testo_originale = f"{titolo} {sommario}".strip()
            if _si(riga["filtro_rilevanza"]) and not e_rilevante(testo_originale, lingua):
                scartati += 1
                continue
            originali = {"titolo_originale": "", "testo_originale": ""}
            if lingua != "it":
                # utils/archivio.py usa titolo_originale contro i doppioni da traduzione.
                originali = {"titolo_originale": titolo, "testo_originale": testo_originale}
                titolo, sommario = (traduci_in_italiano(t, lingua) for t in (titolo, sommario))
            documenti.append(documento(
                "feeds", tipo, titolo, f"{titolo} {sommario}".strip(), voce.get("link", ""), data_voce(voce),
                nome_testata=nome, tipo_fonte=tipo, trust_tier=riga["trust_tier"].strip(), **originali))
        logger.info("%s: %d rilevanti, %d scartati", nome, len(documenti) - prima, scartati)
    return documenti


if __name__ == "__main__":
    salva(scarica_feeds(), "feeds")
