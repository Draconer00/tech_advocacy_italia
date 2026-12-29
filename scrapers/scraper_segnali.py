"""
Segnali: cosa pubblicano poche persone che possono anticipare le notizie.

Le persone stanno in data/utils/segnali.csv (feed RSS o profilo Bluesky, che si
legge senza chiave dalla API pubblica). Non sono fonti verificate: restano in un
file proprio e non entrano mai tra le notizie.

Uso: python scrapers/scraper_segnali.py [giorni]   (10 se non indicati)

Da Bluesky si prendono solo i post propri, non risposte né ricondivisioni. Con
filtro_rilevanza=si si salvano solo quelli sui temi del radar: gli altri post di una
persona non ci riguardano. Chi chiede a Bluesky di non essere letto senza accesso
viene saltato.
"""
import csv
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scrapers.comune import DATA, data_voce, documento, leggi_voce, salva, scarica_feed, scarica_json
from scrapers.scraper_feeds import e_rilevante
from utils.logger_config import setup_logger
from utils.traduzione import traduci_in_italiano

logger = setup_logger(__name__)

GIORNI = 10
API_BLUESKY = "https://public.api.bsky.app/xrpc/app.bsky.feed.getAuthorFeed"
MAX_PAGINE = 5
# La lingua dichiarata nei post è spesso sbagliata: si contano le parole più comuni.
_COMUNI = {"it": re.compile(r"\b(?:il|la|di|che|non|per|una|del|della|sono|con|più|gli|è)\b", re.I),
           "en": re.compile(r"\b(?:the|of|and|to|is|that|for|with|are|this|it|on|was|has)\b", re.I)}


def carica_persone(percorso: Path = DATA / "utils" / "segnali.csv") -> list[dict]:
    with open(percorso, encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if r["attivo"] == "si"]


def lingua_di(testo: str, predefinita: str) -> str:
    conta = {k: len(regex.findall(testo)) for k, regex in _COMUNI.items()}
    return predefinita if conta["it"] == conta["en"] else max(conta, key=conta.get)


def _recente(data: str, dal: datetime) -> bool:
    """Una data illeggibile non fa scartare la voce."""
    d = pd.to_datetime(data, errors="coerce", utc=True)
    return pd.isna(d) or d >= dal


def leggi_post(elemento: dict) -> dict | None:
    """Post di Bluesky come {titolo, sommario, url, data, link}; None se non è un post proprio."""
    if "reason" in elemento or "reply" in elemento:
        return None
    post = elemento["post"]
    record, allegato = post["record"], post.get("embed") or {}
    scheda = allegato.get("external") or (allegato.get("media") or {}).get("external") or {}
    profilo, codice = post["author"]["handle"], post["uri"].rsplit("/", 1)[-1]
    return {"titolo": " ".join(record.get("text", "").split()), "sommario": scheda.get("title", ""),
            "url": f"https://bsky.app/profile/{profilo}/post/{codice}", "data": record.get("createdAt", ""),
            "link": scheda.get("uri", "")}


def _da_bluesky(persona: dict, dal: datetime) -> list[dict]:
    voci, cursore = [], None
    for _ in range(MAX_PAGINE):
        parametri = {"actor": persona["indirizzo"], "limit": 100, "filter": "posts_no_replies"}
        pagina = scarica_json(persona["nome"], API_BLUESKY, {**parametri, **({"cursor": cursore} if cursore else {})})
        elementi = (pagina or {}).get("feed", [])
        propri = [e for e in elementi if "reason" not in e]
        if any(x.get("val") == "!no-unauthenticated" for e in propri for x in e["post"]["author"].get("labels") or []):
            logger.warning("%s: chiede di non essere letto senza accesso, saltato", persona["nome"])
            return []
        voci += [v for v in map(leggi_post, elementi) if v and v["titolo"] and _recente(v["data"], dal)]
        cursore = (pagina or {}).get("cursor")
        # Il profilo è in ordine di data: oltre il periodo ci si ferma.
        if not cursore or propri and not _recente(propri[-1]["post"]["record"].get("createdAt", ""), dal):
            return voci
    logger.warning("%s: letti solo i primi %d post", persona["nome"], MAX_PAGINE * 100)
    return voci


def _da_rss(voci: list, dal: datetime) -> list[dict]:
    lette = []
    for voce in voci:
        titolo, sommario = leggi_voce(voce)
        if titolo and _recente(data_voce(voce), dal):
            lette.append({"titolo": titolo, "sommario": sommario, "url": voce.get("link", ""),
                          "data": data_voce(voce), "link": ""})
    return lette


def scarica_segnali(giorni: int = GIORNI) -> list[dict]:
    dal = datetime.now(timezone.utc) - timedelta(days=giorni)
    persone = carica_persone()
    feed = scarica_feed({p["nome"]: p["indirizzo"] for p in persone if p["tipo"] == "rss"})
    documenti = []
    for p in persone:
        voci = _da_rss(feed.get(p["nome"], []), dal) if p["tipo"] == "rss" else _da_bluesky(p, dal)
        prima = len(documenti)
        for v in voci:
            originale = f"{v['titolo']} {v['sommario']}".strip()
            lingua = lingua_di(originale, p["lingua"])
            if p["filtro_rilevanza"] == "si" and not e_rilevante(originale, lingua):
                continue
            titolo, sommario, extra = v["titolo"], v["sommario"], {"titolo_originale": "", "testo_originale": ""}
            if lingua != "it":
                # utils/archivio.py usa titolo_originale contro i doppioni da traduzione.
                extra = {"titolo_originale": titolo, "testo_originale": originale}
                titolo, sommario = (traduci_in_italiano(t, lingua) for t in (titolo, sommario))
            documenti.append(documento("segnali", p["tipo"], titolo, f"{titolo} {sommario}".strip(), v["url"], v["data"],
                                       persona=p["nome"], link_citato=v["link"], lingua_originale=lingua, **extra))
        logger.info("%s: %d sui temi del radar, %d non salvati", p["nome"], len(documenti) - prima,
                    len(voci) - len(documenti) + prima)
    return documenti


if __name__ == "__main__":
    salva(scarica_segnali(int(sys.argv[1]) if len(sys.argv) > 1 else GIORNI), "segnali")
