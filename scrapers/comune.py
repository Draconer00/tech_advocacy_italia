"""
Funzioni comuni agli scraper: download dei feed, schema dei documenti, salvataggio.

Un feed che non risponde o è vuoto viene segnalato nei log, con una copia grezza
della risposta in data/snapshots/, e non ferma gli altri.
"""
import hashlib
import os
import re
import time
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import feedparser
import pandas as pd
import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from utils.logger_config import setup_logger

logger = setup_logger(__name__)

DATA = Path(__file__).resolve().parent.parent / "data"
TIMEOUT = 15
_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; AdvocacyRadar/1.0)"}
_RETRY = Retry(total=3, backoff_factor=1, status_forcelist=(429, 500, 502, 503, 504), raise_on_status=False)

# Termini specifici del dominio, per corpora che coprono ogni materia (Corte di
# Giustizia UE, Gazzetta Ufficiale). Le parole singole generiche danno falsi
# positivi: "libertà" intercettava le estradizioni ("Spazio di libertà, sicurezza e giustizia").
PAROLE_DIGITALE_STRETTE: frozenset[str] = frozenset({
    "protezione dei dati", "protezione dati", "dati personali",
    "intelligenza artificiale", "ai act", "servizi digitali",
    "mercati digitali", "gdpr", "cybersicurezza", "sicurezza informatica",
    "dati biometrici", "dato biometrico", "sorveglianza digitale",
    "sorveglianza di massa", "piattaforme digitali", "piattaforma online",
    "diritti digitali", "algoritmo decisionale", "algoritmi decisionali",
    "nis2", "eidas", "dora",
})


def contiene(testo: str, parole: Iterable[str]) -> bool:
    testo = testo.lower()
    return any(p in testo for p in parole)


def pulisci_html(testo: str) -> str:
    return BeautifulSoup(testo, "html.parser").get_text(separator=" ").strip() if testo else ""


def salva_snapshot(nome: str, contenuto: bytes) -> None:
    cartella = DATA / "snapshots"
    cartella.mkdir(parents=True, exist_ok=True)
    percorso = cartella / f"{re.sub(r'[^0-9A-Za-z]+', '_', nome)[:40]}_{datetime.now():%Y%m%d_%H%M%S}.html"
    percorso.write_bytes(contenuto)
    logger.warning("Risposta grezza di '%s' salvata in %s", nome, percorso)


def _scarica_feed(nome: str, url: str) -> list:
    risposta = None
    try:
        with requests.Session() as sessione:
            sessione.mount("https://", HTTPAdapter(max_retries=_RETRY))
            for attesa in (0, 5):  # la Gazzetta a volte dà una pagina senza voci: si ritenta una volta
                time.sleep(attesa)
                risposta = sessione.get(url, headers=_HEADERS, timeout=TIMEOUT)
                risposta.raise_for_status()
                # L'indirizzo serve a feedparser per completare i link relativi.
                voci = feedparser.parse(risposta.content, response_headers={
                    "content-location": risposta.url,
                    "content-type": risposta.headers.get("content-type", ""),
                }).entries
                if voci:
                    return voci
        logger.warning("%s: feed vuoto o indirizzo cambiato (%s)", nome, url)
    except Exception as e:
        logger.error("%s: feed non scaricato: %s", nome, e)
    if risposta is not None:
        salva_snapshot(nome, risposta.content)
    return []


def leggi_chiave(nome: str) -> str:
    """Chiave di un'API dall'ambiente (CI) o dal file .env (in locale), "" se manca."""
    if os.environ.get(nome):
        return os.environ[nome].strip()
    percorso = DATA.parent / ".env"
    righe = percorso.read_text(encoding="utf-8").splitlines() if percorso.exists() else []
    return next((r.split("=", 1)[1].strip().strip("\"'") for r in righe if r.startswith(f"{nome}=")), "")


def scarica_json(nome: str, url: str, parametri: dict, snapshot: bool = True,
                 intestazioni: dict | None = None) -> dict | None:
    """Risposta JSON di un archivio pubblico, o None se non è leggibile (segnalato nei log)."""
    risposta = None
    try:
        with requests.Session() as sessione:
            sessione.mount("https://", HTTPAdapter(max_retries=_RETRY))
            risposta = sessione.get(url, params=parametri, headers={**_HEADERS, **(intestazioni or {})}, timeout=60)
            risposta.raise_for_status()
            return risposta.json()
    except Exception as e:
        logger.error("%s: dati non scaricati: %s", nome, e)
    if risposta is not None and snapshot:
        salva_snapshot(nome, risposta.content)
    return None


def scarica_feed(fonti: dict[str, str]) -> dict[str, list]:
    """{nome: url} -> {nome: voci}, in parallelo e nell'ordine dato."""
    with ThreadPoolExecutor(max_workers=8) as executor:
        return dict(zip(fonti, executor.map(_scarica_feed, fonti.keys(), fonti.values())))


def leggi_voce(voce) -> tuple[str, str]:
    """(titolo, sommario) di una voce RSS, senza HTML."""
    return pulisci_html(voce.get("title", "")), pulisci_html(voce.get("summary", voce.get("description", "")))


def articolo_voce(voce) -> str:
    """Testo completo dell'articolo, HTML com'è, se il feed lo pubblica e dice più del sommario; altrimenti ""."""
    completo = max((c.get("value") or "" for c in voce.get("content", [])), key=len, default="")
    return completo if len(pulisci_html(completo)) > len(pulisci_html(voce.get("summary", ""))) else ""


def data_voce(voce) -> str:
    return voce.get("published", voce.get("updated", ""))


def documento(fonte: str, tipo: str, titolo: str, testo: str, url: str, data: str, **extra) -> dict:
    """Documento nello schema comune; `extra` sono le colonne proprie della fonte."""
    impronta = hashlib.sha256(testo.encode("utf-8")).hexdigest()
    return {
        "id_univoco": impronta,
        "fonte": fonte,
        "data_pubblicazione": data,
        "data_scraping": datetime.now().isoformat(),
        "titolo": titolo,
        "url": url,
        "tipo_contenuto": tipo,
        "lingua": "it",
        "testo_completo": testo,
        "hash_contenuto": impronta,
        **extra,
    }


def salva(documenti: list[dict], nome: str) -> None:
    """Aggiunge i documenti a data/raw/<nome>_sample.csv, senza ripetere gli stessi testi."""
    if not documenti:
        logger.warning("%s: nessun documento raccolto", nome)
        return
    percorso = DATA / "raw" / f"{nome}_sample.csv"
    percorso.parent.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(documenti)
    if percorso.exists():
        df = pd.concat([pd.read_csv(percorso), df], ignore_index=True)
    df = df.drop_duplicates(subset=["hash_contenuto"], keep="last")
    df.to_csv(percorso, index=False)
    logger.info("%s: %d documenti raccolti, %d in totale in %s", nome, len(documenti), len(df), percorso)
