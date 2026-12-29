"""
Scraper per gli archivi istituzionali con ricerca (non sono feed RSS):
  consultazioni_ue  consultazioni della Commissione aperte al pubblico ("Have your say")
  consultazioni_verifiche  a ogni giro, tutte quelle aperte anche fuori tema: serve a
                    vedere proroghe e chiusure anticipate (app/consultazioni.py)
  eurlex            atti e sentenze UE (SPARQL dell'Ufficio delle pubblicazioni)
  senato            disegni di legge di Senato e Camera (SPARQL di dati.senato.it)

Uso: python scrapers/scraper_dati_aperti.py [giorni]
`giorni` (predefinito 60: EUR-Lex pubblica i testi italiani in ritardo) allarga la
ricerca in EUR-Lex e Senato, per recuperare lo storico.

Titolo e testo sono composti solo con campi della fonte. Se un documento cambia
(scadenza prorogata, nuovo stato di un disegno di legge) l'archivio conserva
entrambe le versioni e l'analisi usa l'ultima.
"""
import hashlib
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scrapers.comune import contiene, documento, pulisci_html, salva, scarica_json
from scrapers.scraper_feeds import e_rilevante
from utils.logger_config import setup_logger
from utils.traduzione import traduci_in_italiano

logger = setup_logger(__name__)

GIORNI = 60
RIPETIZIONI_EURLEX = 6
# Questi archivi coprono ogni materia: solo termini specifici, cercati come parti di parola.
TERMINI = (
    "dati personali", "protezione dei dati", "dati sanitari", "privacy", "intelligenza artificiale",
    "sistemi di ia", "algoritm", "servizi digitali", "mercati digitali", "equità digitale",
    "identità digitale", "piattaforme digitali", "piattaforme online", "social network", "social media",
    "reti sociali", "cibersicurezza", "cybersicurezza", "cibernetic", "sicurezza informatica",
    "riconoscimento facciale", "biometric", "sorveglianza di massa", "videosorveglianza",
    "intercettazion", "captator", "crittografi", "disinformazione", "cyberbullismo",
    "2016/679", "2022/1925", "2022/2065", "2024/1689",  # GDPR, DMA, DSA, AI Act
)
# "." al posto degli spazi: nei titoli di EUR-Lex a volte sono spazi non separabili.
_FILTRO = "|".join(TERMINI).replace(" ", ".")

_HYS = "https://ec.europa.eu/info/law/better-regulation"
_EURLEX = "https://publications.europa.eu/webapi/rdf/sparql"
_SENATO = "https://dati.senato.it/sparql"

# Atti (3), proposte e comunicazioni della Commissione (5), sentenze, ordinanze e
# conclusioni (6). Esclusi bilanci delle agenzie e avvisi, che ripetono gli stessi atti.
_RE_CELEX = re.compile(r"3\d{4}[A-Z]|5\d{4}(?:PC|DC|XC)|6\d{4}(?:CJ|CC|CO|TJ|TO)")

_QUERY_EURLEX = """PREFIX cdm: <http://publications.europa.eu/ontology/cdm#>
SELECT DISTINCT ?celex ?data ?titolo WHERE {{
  ?atto cdm:work_date_document ?data; cdm:resource_legal_id_celex ?celex.
  FILTER(?data >= "{da}"^^<http://www.w3.org/2001/XMLSchema#date>)
  ?testo cdm:expression_belongs_to_work ?atto; cdm:expression_title ?titolo;
         cdm:expression_uses_language <http://publications.europa.eu/resource/authority/language/ITA>.
  FILTER(REGEX(STR(?titolo), "{filtro}", "i"))
}} ORDER BY DESC(?data)"""

_QUERY_SENATO = """PREFIX osr: <http://dati.senato.it/osr/>
SELECT DISTINCT ?id ?titolo ?fase ?stato ?data ?iniziativa WHERE {{
  ?ddl a osr:Ddl; osr:idFase ?id; osr:titolo ?titolo; osr:fase ?fase; osr:statoDdl ?stato; osr:dataStatoDdl ?data.
  OPTIONAL {{ ?ddl osr:descrIniziativa ?iniziativa }}
  FILTER(STR(?data) >= "{da}" && REGEX(STR(?titolo), "{filtro}", "i"))
}} ORDER BY ?data"""


def _sparql(nome: str, url: str, query: str, giorni: int) -> list[dict]:
    query = query.format(da=date.today() - timedelta(days=giorni), filtro=_FILTRO)
    risposta = scarica_json(nome, url, {"query": query, "format": "application/sparql-results+json"})
    return [{k: v["value"].strip() for k, v in r.items()} for r in risposta["results"]["bindings"]] if risposta else []


def scadenza_aperta(stati: list[dict], oggi: date) -> tuple[str, date] | None:
    """(data di apertura, ultimo giorno) della fase aperta che chiude per prima."""
    aperte = []
    for s in stati:
        if s.get("receivingFeedbackStatus") == "OPEN" and s.get("feedbackEndDate"):
            fine = datetime.strptime(s["feedbackEndDate"][:10], "%Y/%m/%d").date()
            if fine >= oggi:
                aperte.append((fine, (s.get("feedbackStartDate") or "")[:10].replace("/", "-")))
    return min(aperte)[::-1] if aperte else None


def _in_italiano(traduzioni: list[dict], campo: str) -> str:
    return next((pulisci_html(t["value"]) for t in traduzioni or []
                 if t.get("language") == "IT" and t.get("field") == campo and t.get("value")), "")


def _scheda(iniziativa: dict) -> dict:
    # La scheda contiene anche i contatti dei funzionari: niente copia grezza in caso di errore.
    codice = int(iniziativa["id"])
    return scarica_json(f"Consultazione {codice}", f"{_HYS}/brpapi/groupInitiatives/{codice}",
                        {"language": "IT"}, snapshot=False) or {}


def _url_consultazione(iniziativa: dict) -> str:
    return f"{_HYS}/have-your-say/initiatives/{int(iniziativa['id'])}_it"


def consultazione_in_tema(titoli: str, testo_it: str, testo_en: str, argomenti: list[str]) -> bool:
    """Parole specifiche ovunque, "digital" solo nel titolo (nei riassunti è ovunque),
    oppure l'argomento assegnato dalla Commissione."""
    return (contiene(testo_it, TERMINI) or e_rilevante(testo_en, "en")
            or "digital" in titoli.lower() or "DIGITAL" in argomenti)


def _consultazione(iniziativa: dict, scheda: dict) -> dict | None:
    periodo = scadenza_aperta(iniziativa.get("currentStatuses", []), date.today())
    if not periodo:
        return None
    traduzioni = scheda.get("initiativeTranslations") or iniziativa.get("initiativeTranslations")
    titolo_en = pulisci_html(iniziativa.get("shortTitle") or "")
    sommario_en = pulisci_html(scheda.get("dossierSummary") or "")
    titolo, sommario = _in_italiano(traduzioni, "SHORT_TITLE"), _in_italiano(traduzioni, "SUMMARY")
    if not consultazione_in_tema(f"{titolo} {titolo_en}", f"{titolo} {sommario}", f"{titolo_en} {sommario_en}",
                                 [a.get("code") for a in scheda.get("topics") or []]):
        return None
    # Traduzione ufficiale se c'è, altrimenti automatica.
    titolo = titolo or traduci_in_italiano(titolo_en, "en")
    sommario = sommario or traduci_in_italiano(sommario_en, "en")
    apertura, fine = periodo
    titolo = f"Consultazione UE fino al {fine:%d/%m/%Y}: {titolo}"
    return documento("consultazioni_ue", "consultazione", titolo, f"{titolo}. {sommario}".strip(),
                     _url_consultazione(iniziativa), apertura,
                     scadenza=fine.isoformat(), titolo_fonte=titolo_en, sommario_fonte=sommario_en)


def _verifica(iniziativa: dict, quando: datetime) -> dict | None:
    periodo = scadenza_aperta(iniziativa.get("currentStatuses", []), quando.date())
    if not periodo:
        return None
    url, momento = _url_consultazione(iniziativa), quando.isoformat(timespec="minutes")
    titolo_en = pulisci_html(iniziativa.get("shortTitle") or "")
    return {"url": url, "hash_contenuto": hashlib.sha256(f"{momento}|{url}|{periodo[1]}".encode()).hexdigest(),
            "data_verifica": momento, "titolo": _in_italiano(iniziativa.get("initiativeTranslations"), "SHORT_TITLE") or titolo_en,
            "titolo_fonte": titolo_en, "apertura": periodo[0], "scadenza": periodo[1].isoformat()}


def _iniziative_aperte() -> tuple[list[dict], bool]:
    """(iniziative di tutte le pagine, True se l'elenco è completo)."""
    trovate, totale, pagina, pagine = {}, None, 0, 1
    while pagina < pagine:
        risposta = scarica_json("Consultazioni UE", f"{_HYS}/brpapi/searchInitiatives",
                                {"language": "IT", "page": pagina, "size": 100, "feedbackStatus": "OPEN"})
        if not risposta:
            break
        blocco = risposta["initiativeResultDtoPage"]
        trovate.update({i["id"]: i for i in blocco["content"]})
        totale, pagine, pagina = blocco["totalElements"], blocco["totalPages"], pagina + 1
    completo = bool(trovate) and len(trovate) >= totale
    if not completo:
        logger.warning("Consultazioni UE: elenco incompleto, lette %d su %s. Il giro non vale come verifica",
                       len(trovate), totale)
    return list(trovate.values()), completo


def scarica_consultazioni() -> tuple[list[dict], list[dict]]:
    """(documenti in tema, verifiche di tutte le consultazioni aperte). Con un elenco incompleto
    le verifiche restano vuote: una consultazione non letta sembrerebbe chiusa."""
    iniziative, completo = _iniziative_aperte()
    with ThreadPoolExecutor(max_workers=4) as executor:
        schede = list(executor.map(_scheda, iniziative))
    quando = datetime.now()
    documenti = [d for d in map(_consultazione, iniziative, schede) if d]
    return documenti, [v for v in (_verifica(i, quando) for i in iniziative) if v] if completo else []


def scarica_eurlex(giorni: int = GIORNI) -> list[dict]:
    righe = {}
    # I server di EUR-Lex non sono allineati tra loro: la stessa ricerca può dare 15 o
    # 25 atti (verificato il 2026-12-28). Si ripete e si uniscono le risposte.
    for r in (r for _ in range(RIPETIZIONI_EURLEX) for r in _sparql("EUR-Lex", _EURLEX, _QUERY_EURLEX, giorni)):
        # "_RES" è la sintesi della sentenza: serve solo finché manca il testo principale.
        celex, _, sintesi = r["celex"].partition("_")
        if _RE_CELEX.match(celex) and (celex not in righe or not sintesi):
            righe[celex] = r
    documenti = []
    for celex, r in righe.items():
        # Nelle sentenze i campi sono separati da "#": organo e data, parti, materia.
        parti = [" ".join(p.split()) for p in r["titolo"].split("#") if p.strip()]
        documenti.append(documento("eurlex", "atto_ue", " ".join(parti[:2]), " ".join(parti),
                                   f"https://eur-lex.europa.eu/legal-content/IT/TXT/?uri=CELEX:{celex}",
                                   r["data"], celex=celex))
    return documenti


def scarica_senato(giorni: int = GIORNI) -> list[dict]:
    documenti = []
    for r in _sparql("Senato", _SENATO, _QUERY_SENATO, giorni):
        titolo = f"Disegno di legge {r['fase']}: {' '.join(r['titolo'].split())}"
        testo = f"{titolo}. Iniziativa: {r.get('iniziativa', 'non indicata')}. Stato: {r['stato']}"
        documenti.append(documento("senato", "disegno_di_legge", titolo, testo,
                                   f"https://www.senato.it/leggi-e-documenti/disegni-di-legge/scheda-ddl?did={r['id']}",
                                   r["data"], stato=r["stato"]))
    return documenti


if __name__ == "__main__":
    giorni = int(sys.argv[1]) if len(sys.argv) > 1 else GIORNI
    consultazioni, verifiche = scarica_consultazioni()
    salva(consultazioni, "consultazioni_ue")
    salva(verifiche, "consultazioni_verifiche")
    salva(scarica_eurlex(giorni), "eurlex")
    salva(scarica_senato(giorni), "senato")
