"""
Scraper per le organizzazioni della società civile (ONG): legge i loro feed RSS
e aggiunge a ogni notizia il profilo di chi l'ha pubblicata.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scrapers.comune import data_voce, documento, salva, scarica_feed

# Profilo di ciascuna ONG monitorata: tipo, area geografica, descrizione e
# focus tematico usati per l'entity linking e il grafo "Network Temi" nella
# dashboard. Registro pubblico e trasparente: chiunque può proporre modifiche
# o l'aggiunta di una nuova organizzazione via PR.
# Nel feed delle ONG ci sono anche un'istituzione e un monitoraggio normativo.
NON_ONG = {'Istituzione Europea', 'Monitoraggio Normativo'}
PROFILI_ONG = {
    "Privacy Network": {
        "tipo_organizzazione": "Associazione Advocacy",
        "area_geografica": "Italia",
        "descrizione": "Associazione italiana per la tutela della privacy e dei diritti digitali",
        "focus": ["dati personali", "sorveglianza", "intelligenza artificiale"],
        "url_sito": "https://privacynetwork.it"
    },
    "Noyb (Privacy UE)": {
        "tipo_organizzazione": "Organizzazione Legale",
        "area_geografica": "Unione Europea",
        "descrizione": "Organizzazione europea che porta avanti casi legali e strategie per applicare il GDPR",
        "focus": ["GDPR", "multate", "contenziosi strategici"],
        "url_sito": "https://noyb.eu"
    },
    "EDRi (Europa)": {
        "tipo_organizzazione": "Rete Europea",
        "area_geografica": "Europa",
        "descrizione": "Rete di oltre 40 organizzazioni che difendono i diritti digitali in UE",
        "focus": ["policy europea", "diritti civili", "regolamentazione"],
        "url_sito": "https://edri.org"
    },
    "AlgorithmWatch": {
        "tipo_organizzazione": "Organizzazione di Ricerca",
        "area_geografica": "Internazionale",
        "descrizione": "Monitora e valuta l'impatto sociale degli algoritmi e dell'intelligenza artificiale",
        "focus": ["auditing algoritmico", "trasparenza IA"],
        "url_sito": "https://algorithmwatch.org"
    },
    "Hermes Center": {
        "tipo_organizzazione": "Centro Ricerca",
        "area_geografica": "Italia",
        "descrizione": "Centro internazionale studi su sicurezza informatica e diritti digitali",
        "focus": ["crittografia", "anonimato", "censura"],
        "url_sito": "https://hermescenter.org"
    },
    "AI Forensics": {
        "tipo_organizzazione": "Organizzazione di Ricerca",
        "area_geografica": "Internazionale",
        "descrizione": "Organizzazione indipendente che investiga e audita sistemi di intelligenza artificiale",
        "focus": ["audit IA", "trasparenza algoritmica", "responsabilità AI"],
        "url_sito": "https://aiforensics.org"
    },
    "Slow Web": {
        "tipo_organizzazione": "Associazione Advocacy",
        "area_geografica": "Italia",
        "descrizione": "Movimento per un web più umano, sostenibile e rispettoso delle persone",
        "focus": ["decentralizzazione", "etica digitale", "sostenibilità"],
        "url_sito": "https://slow-web.it"
    },
    "NINA": {
        "tipo_organizzazione": "Progetto Culturale",
        "area_geografica": "Italia",
        "descrizione": "Not Intelligent Not Artificial - Critica e analisi sull'intelligenza artificiale",
        "focus": ["critica IA", "filosofia tecnologica"],
        "url_sito": "https://ninabot.org"
    },
    "The Good Lobby Italia": {
        "tipo_organizzazione": "Organizzazione Advocacy",
        "area_geografica": "Italia",
        "descrizione": "Formazione e attivismo per la partecipazione democratica e il lobbying civico",
        "focus": ["democrazia", "trasparenza istituzionale"],
        "url_sito": "https://thegoodlobby.it"
    },
    "Amnesty Italia": {
        "tipo_organizzazione": "Organizzazione Diritti Umani",
        "area_geografica": "Italia",
        "descrizione": "Sezione italiana di Amnesty International per la difesa dei diritti umani",
        "focus": ["diritti umani", "giustizia"],
        "url_sito": "https://amnesty.it"
    },
    "Antigone": {
        "tipo_organizzazione": "Associazione",
        "area_geografica": "Italia",
        "descrizione": "Associazione per i diritti e le garanzie nel sistema penitenziario",
        "focus": ["carceri", "giustizia penale"],
        "url_sito": "https://antigone.it"
    },
    "Italiani Senza Cittadinanza": {
        "tipo_organizzazione": "Rete Advocacy",
        "area_geografica": "Italia",
        "descrizione": "Rete per i diritti dei migranti e la cittadinanza universale",
        "focus": ["cittadinanza", "migrazioni"],
        "url_sito": "https://italianisenzacittadinanza.it"
    },
    "SOMO (Multinazionali)": {
        "tipo_organizzazione": "Centro Ricerca",
        "area_geografica": "Internazionale",
        "descrizione": "Organizzazione che monitora l'impatto delle multinazionali sui diritti umani",
        "focus": ["corporate accountability", "diritti economici"],
        "url_sito": "https://somo.nl"
    },
    "STRALI": {
        "tipo_organizzazione": "Centro Studi",
        "area_geografica": "Italia",
        "descrizione": "Studi e ricerche su lavoro, diritti e trasformazioni sociali",
        "focus": ["lavoro", "economia"],
        "url_sito": "https://strali.org"
    },
    "Access Now": {
        "tipo_organizzazione": "Organizzazione Internazionale",
        "area_geografica": "Internazionale",
        "descrizione": "Difende i diritti digitali nel mondo intero",
        "focus": ["internet freedom", "shutdown", "sorveglianza"],
        "url_sito": "https://www.accessnow.org"
    },
    "Electronic Frontier Foundation": {
        "tipo_organizzazione": "Organizzazione Legale",
        "area_geografica": "Internazionale",
        "descrizione": "Prima organizzazione mondiale per la difesa dei diritti digitali",
        "focus": ["libertà digitale", "crittografia", "brevetti"],
        "url_sito": "https://www.eff.org"
    },
    "Privacy International": {
        "tipo_organizzazione": "Organizzazione di Ricerca",
        "area_geografica": "Internazionale",
        "descrizione": "Monitora lo stato della privacy a livello globale",
        "focus": ["sorveglianza di massa", "dati personali", "AI"],
        "url_sito": "https://privacyinternational.org"
    },
    "Open Rights Group": {
        "tipo_organizzazione": "Organizzazione Advocacy",
        "area_geografica": "Regno Unito",
        "descrizione": "Organizzazione britannica per i diritti digitali",
        "focus": ["GDPR", "sorveglianza", "open data"],
        "url_sito": "https://www.openrightsgroup.org"
    },
    "EDPS Garante Privacy UE": {
        "tipo_organizzazione": "Istituzione Europea",
        "area_geografica": "Unione Europea",
        "descrizione": "Garante Europeo per la Protezione dei Dati",
        "focus": ["GDPR", "applicazione normativa", "IA"],
        "url_sito": "https://edps.europa.eu"
    },
    "Commissione Europea DG Connect": {
        "tipo_organizzazione": "Istituzione Europea",
        "area_geografica": "Unione Europea",
        "descrizione": "Direzione Generale Rete e Contenuti Digitali",
        "focus": ["AI Act", "Digital Services Act", "DMA"],
        "url_sito": "https://digital-strategy.ec.europa.eu"
    },
    "Consiglio d'Europa": {
        "tipo_organizzazione": "Istituzione Internazionale",
        "area_geografica": "Europa",
        "descrizione": "Convenzione Diritti Umani e diritto tecnologico",
        "focus": ["diritti umani", "governance AI", "etica"],
        "url_sito": "https://www.coe.int"
    },
    "AI Act Monitor": {
        "tipo_organizzazione": "Monitoraggio Normativo",
        "area_geografica": "Unione Europea",
        "descrizione": "Monitoraggio indipendente dell'implementazione dell'AI Act",
        "focus": ["AI Act", "regolamentazione IA", "conformità"],
        "url_sito": "https://artificialintelligenceact.eu",
        "posizione_geografica": 0.7,
        "posizione_tipologica": 0.8
    }
}

# Senza feed utilizzabile al 2026-12-24, quindi non interrogate: AI Forensics,
# Italiani Senza Cittadinanza (404), Slow Web, NINA (sito irraggiungibile),
# Amnesty Italia (500), Consiglio d'Europa (403). Il profilo resta in PROFILI_ONG.
# Amnesty International è in feeds.csv (serve il filtro), EDPS in scraper_rss_eu.
FONTI_ONG = {
    # --- Core Tech Advocacy & Privacy ---
    "Privacy Network": "https://privacy-network.it/feed/",
    "Hermes Center": "https://www.hermescenter.org/feed/",
    "EDRi (Europa)": "https://edri.org/feed/",
    "Noyb (Privacy UE)": "https://noyb.eu/en/rss.xml",
    "AlgorithmWatch": "https://algorithmwatch.org/en/feed/",

    # --- Diritti Civili, Sociali & Trasparenza ---
    "The Good Lobby Italia": "https://www.thegoodlobby.it/feed/",
    "Antigone": "https://www.antigone.it/news?format=feed&type=rss",
    "SOMO (Multinazionali)": "https://www.somo.nl/feed/",
    "STRALI": "https://www.strali.org/feed/",

    # --- Organizzazioni Internazionali ---
    "Access Now": "https://www.accessnow.org/feed/",
    "Electronic Frontier Foundation": "https://www.eff.org/rss/updates.xml",
    "Privacy International": "https://privacyinternational.org/rss.xml",
    "Open Rights Group": "https://www.openrightsgroup.org/feed/",

    # --- Istituzioni Europee ---
    "Commissione Europea DG Connect": "https://digital-strategy.ec.europa.eu/en/rss.xml",
    "AI Act Monitor": "https://artificialintelligenceact.eu/feed/"
}


def scarica_ong() -> list[dict]:
    notizie = []
    for nome, voci in scarica_feed(FONTI_ONG).items():
        profilo = PROFILI_ONG[nome]
        for voce in voci:
            # Il testo resta grezzo, HTML compreso: lo ripulisce nlp/text_analysis.py.
            titolo = voce.get("title", "")
            notizie.append(documento(
                "ong", "comunicato", titolo, f"{titolo} {voce.get('summary', '')}", voce.get("link", ""),
                data_voce(voce), nome_organizzazione=nome, tipo_organizzazione=profilo["tipo_organizzazione"],
                area_geografica=profilo["area_geografica"], descrizione_organizzazione=profilo["descrizione"]))
    return notizie


if __name__ == "__main__":
    salva(scarica_ong(), "ong")
