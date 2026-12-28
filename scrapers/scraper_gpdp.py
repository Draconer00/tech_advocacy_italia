"""
Scraper per il sito del Garante per la protezione dei dati personali (GPDP):
estrae provvedimenti e comunicati, seguendo i redirect intermedi con cui il
sito pubblica il testo integrale dei documenti.
"""
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import requests
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scrapers.comune import contiene, documento, salva, salva_snapshot
from utils.logger_config import setup_logger

logger = setup_logger(__name__)

SITO = "https://www.garanteprivacy.it"
_TITOLI_ESCLUSI = (
    "agenda", "eventi", "newsletter", "convegno", "seminario", "podcast", "comunicato", "comunicati",
    "stampa", "notizia", "news", "avviso", "annuncio",
)
_MESI = ("gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio",
         "agosto", "settembre", "ottobre", "novembre", "dicembre")
_DATA = rf"(\d{{1,2}})°?\s+({'|'.join(_MESI)})\s+(20\d\d)"
_RE_DATA_TITOLO = re.compile(rf"^\s*provvedimento del\s+{_DATA}", re.I)
_RE_DATA_TESTO = (
    re.compile(rf"^\s*newsletter n\.\s*\d+\s+del(?:l['’])?\s*{_DATA}", re.I),
    re.compile(rf"\bRoma,\s+{_DATA}", re.I),  # chiusura dei comunicati
)


def estrai_data_pubblicazione(titolo: str, testo: str) -> str:
    """Data dichiarata nel documento (ISO), o '' se non c'è: il sito non la espone
    altrove, e la data di raccolta non va spacciata per data di pubblicazione."""
    trovata = _RE_DATA_TITOLO.search(titolo) or next(
        (m for m in (r.search(testo) for r in _RE_DATA_TESTO) if m), None)
    if not trovata:
        return ""
    giorno, mese, anno = trovata.groups()
    try:
        return date(int(anno), _MESI.index(mese.lower()) + 1, int(giorno)).isoformat()
    except ValueError:
        return ""


def _link_redirect(pagina: BeautifulSoup) -> str | None:
    """Destinazione delle pagine intermedie ('clicca qui' o meta-refresh)."""
    testo = pagina.text.lower()
    if "redirect automatico" not in testo and "clicca qui" not in testo:
        return None
    link = pagina.find("a", string=lambda t: t and "clicca qui" in t.lower())
    if link and link.has_attr("href"):
        return link["href"]
    meta = pagina.find("meta", attrs={"http-equiv": lambda x: x and x.lower() == "refresh"})
    trovato = re.search(r"url=(.+)", meta.get("content", ""), re.I) if meta else None
    return trovato[1].strip("'\" ") if trovato else None


def estrai_testo(url: str, sessione: requests.Session) -> str:
    """Testo integrale del documento, o '' se la pagina non si legge."""
    risposta = None
    try:
        for _ in range(2):  # la pagina e, se è solo un rimando, la sua destinazione
            time.sleep(1)
            risposta = sessione.get(url, timeout=10)
            risposta.raise_for_status()
            pagina = BeautifulSoup(risposta.content, "html.parser")
            destinazione = _link_redirect(pagina)
            if not destinazione:
                break
            url = SITO + destinazione if destinazione.startswith("/") else destinazione
    except Exception as e:
        logger.error("Testo non estratto da %s: %s", url, e)
        if risposta is not None:
            salva_snapshot("garante", risposta.content)
        return ""
    paragrafi = (p.text.strip() for p in pagina.find_all("p"))
    testo = " ".join(p for p in paragrafi if len(p) > 20 or p.startswith("Roma,"))  # la data può essere breve
    return testo if len(testo) >= 50 else pagina.text.strip()[:1000]


def scarica_gpdp() -> list[dict]:
    sessione = requests.Session()
    sessione.headers["User-Agent"] = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
    try:
        risposta = sessione.get(SITO + "/", timeout=10)
        risposta.raise_for_status()
    except requests.RequestException as e:
        logger.error("Garante non raggiungibile: %s", e)
        return []

    titoli: dict[str, str] = {}  # url -> titolo
    for a in BeautifulSoup(risposta.content, "html.parser").find_all("a", href=True):
        link, titolo = a["href"], a.text.strip()
        if "docweb" in link and len(titolo) > 10 and not contiene(titolo, _TITOLI_ESCLUSI):
            titoli.setdefault(SITO + link if link.startswith("/") else link, titolo)
    titoli = dict(list(titoli.items())[:10])
    if not titoli:
        logger.warning("Garante: nessun documento in home page, forse è cambiata")
        salva_snapshot("garante_home", risposta.content)

    with ThreadPoolExecutor(max_workers=4) as executor:
        testi = executor.map(lambda url: estrai_testo(url, sessione), titoli)
    # Senza testo il documento non si salva: è già nei log e torna al prossimo giro.
    return [documento("gpdp", "provvedimento", titolo, testo, url, estrai_data_pubblicazione(titolo, testo))
            for (url, titolo), testo in zip(titoli.items(), testi) if testo]


if __name__ == "__main__":
    salva(scarica_gpdp(), "gpdp")
