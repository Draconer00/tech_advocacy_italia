"""
Raccolta di articoli scientifici sui diritti digitali da OpenAlex (https://openalex.org),
catalogo aperto con metadati CC0.

Uso: python scrapers/scraper_ricerca.py [giorni]
`giorni` (predefinito 60: gli articoli entrano nel catalogo in ritardo) allarga la ricerca.

Si cercano i termini nel TITOLO: nel riassunto basta un accenno al GDPR per far
entrare studi di medicina o marketing. Solo articoli di riviste riconosciute
(elenco "core" di OpenAlex), di scienze sociali e diritto, con riassunto.
Titolo e riassunto restano nella lingua originale.

Una seconda ricerca trova gli articoli che nominano un'ONG monitorata nel testo
completo (colonna ong_citate). OpenAlex non restituisce la frase, quindi la
citazione è probabile, non verificata.

Chiave gratuita in OPENALEX_API_KEY (variabile d'ambiente o file .env). Senza, la
ricerca funziona con un limite giornaliero dieci volte più basso.
"""
import hashlib
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scrapers.comune import documento, leggi_chiave, pulisci_html, salva, scarica_json
from utils.logger_config import setup_logger

logger = setup_logger(__name__)

GIORNI = 60
PER_PAGINA = 100
MAX_PAGINE = 10
MAX_AUTORI = 4
_URL = "https://api.openalex.org/works"
_CAMPI = ("id,doi,title,publication_date,language,authorships,primary_location,open_access,"
          "abstract_inverted_index")
_FILTRI = ("type:article,has_abstract:true,is_retracted:false,language:en|it|fr|de|es,"
           "primary_location.source.is_core:true,primary_topic.field.id:33")  # 33 = scienze sociali e diritto

# Una ricerca per riga, al massimo 6 termini: oltre 5 operatori OpenAlex rallenta le richieste.
RICERCHE = (
    ("facial recognition", "spyware", "mass surveillance", "predictive policing", "biometric identification", "digital surveillance"),
    ("Digital Services Act", "Digital Markets Act", "content moderation", "platform governance", "disinformation law"),
    ("AI Act", "algorithmic accountability", "algorithmic discrimination", "automated decision-making", "artificial intelligence regulation"),
    ("GDPR", "data protection", "right to privacy", "personal data", "data governance act"),
    ("digital rights", "internet shutdown", "digital sovereignty", "encryption", "internet censorship"),
    ("age verification", "children's digital rights", "algorithmic management", "workplace surveillance"),
    ("diritti digitali", "protezione dei dati", "intelligenza artificiale", "sorveglianza"),
)

# Solo nomi che non si confondono con parole comuni. "Access now" lo è: serve un termine in più.
CITAZIONI = {
    "Noyb (Privacy UE)": "noyb",
    "EDRi (Europa)": "EDRi",
    "AlgorithmWatch": "AlgorithmWatch",
    "Electronic Frontier Foundation": '"Electronic Frontier Foundation"',
    "Privacy International": '"Privacy International"',
    "Open Rights Group": '"Open Rights Group"',
    "Access Now": '"Access Now" AND ("digital rights" OR "internet shutdowns")',
}


def testo_da_indice(indice: dict | None) -> str:
    """OpenAlex dà il riassunto come {parola: [posizioni]}: lo riporta in ordine."""
    posizioni = sorted((p, parola) for parola, pp in (indice or {}).items() for p in pp)
    return " ".join(parola for _, parola in posizioni)


def articolo(voce: dict, ong: list[str]) -> dict:
    titolo = pulisci_html(voce.get("title") or "")
    riassunto = pulisci_html(testo_da_indice(voce.get("abstract_inverted_index")))
    autori = [a["author"]["display_name"] for a in voce.get("authorships") or [] if a.get("author", {}).get("display_name")]
    rivista = ((voce.get("primary_location") or {}).get("source") or {}).get("display_name") or ""
    accesso = voce.get("open_access") or {}
    citate = "|".join(sorted(ong))
    # Una citazione trovata più tardi conta come nuova versione, così entra in archivio.
    extra = {"hash_contenuto": hashlib.sha256(f"{riassunto}|{citate}".encode()).hexdigest()} if citate else {}
    return documento(
        "ricerca", "articolo_scientifico", titolo, riassunto, voce.get("doi") or voce["id"],
        voce.get("publication_date") or "", lingua=voce.get("language") or "",
        autori=", ".join(autori[:MAX_AUTORI]) + (" e altri" if len(autori) > MAX_AUTORI else ""),
        rivista=rivista, accesso_aperto=accesso.get("oa_url") or "", id_openalex=voce["id"], ong_citate=citate, **extra)


def _cerca(nome: str, filtro: str, intestazioni: dict) -> list[dict]:
    voci = []
    for pagina in range(1, MAX_PAGINE + 1):
        risposta = scarica_json(f"OpenAlex ({nome})", _URL, {
            "filter": f"{filtro},{_FILTRI}", "select": _CAMPI, "sort": "publication_date:desc",
            "per-page": PER_PAGINA, "page": pagina}, intestazioni=intestazioni)
        if not risposta or not risposta["results"]:
            return voci
        voci += risposta["results"]
        if len(voci) >= risposta["meta"]["count"]:
            return voci
    logger.warning("OpenAlex (%s): letti solo i primi %d risultati", nome, len(voci))
    return voci


def scarica_ricerca(giorni: int = GIORNI) -> list[dict]:
    chiave = leggi_chiave("OPENALEX_API_KEY")
    if not chiave:
        logger.warning("OPENALEX_API_KEY non impostata: limite giornaliero ridotto")
    # La chiave va nell'intestazione, non nell'indirizzo: così non finisce mai nei log.
    intestazioni = {"Authorization": f"Bearer {chiave}"} if chiave else {}
    oggi = date.today()
    # Le riviste datano gli articoli anche mesi avanti: si prendono quando la data arriva.
    periodo = f"from_publication_date:{oggi - timedelta(days=giorni)},to_publication_date:{oggi}"
    trovati, citazioni = {}, {}
    for termini in RICERCHE:
        query = " OR ".join(f'"{t}"' for t in termini)
        for voce in _cerca(termini[0], f"title.search:{query},{periodo}", intestazioni):
            trovati[voce["id"]] = voce
    for ong, query in CITAZIONI.items():
        for voce in _cerca(ong, f"fulltext.search:{query},{periodo}", intestazioni):
            trovati[voce["id"]] = voce
            citazioni.setdefault(voce["id"], []).append(ong)
    return [articolo(v, citazioni.get(i, [])) for i, v in trovati.items() if v.get("title")]


if __name__ == "__main__":
    salva(scarica_ricerca(int(sys.argv[1]) if len(sys.argv) > 1 else GIORNI), "ricerca")
