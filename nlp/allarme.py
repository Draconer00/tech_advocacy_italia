"""
Punteggio di urgenza da 1 a 5, a regole. Da 3 in su la notizia è rilevante.

  5 agire subito   4 importante   3 rilevante   2 marginale   1 minima

Si parte da 2 e ogni segnale aggiunge o toglie punti. L'elenco dei segnali
scattati resta in allarme_motivo, così chi legge può verificare il punteggio.
I segnali si cercano nel titolo e all'inizio del testo, mai in tutto il
documento: una parola citata a metà di un articolo lungo non dice di che si tratta.

Conta anche il tipo di notizia. Impatto alto: decisioni, sanzioni, report, ricerche,
appelli e campagne. Impatto basso: riflessioni, curiosità e passaggi intermedi di un
procedimento, che valgono meno della sua conclusione.

Pesi scelti a mano sulle notizie etichettate il 2026-12-28 e il 2026-12-29 (tre fogli);
il tipo di notizia segue i criteri indicati da chi le ha valutate.
`python nlp/valuta_urgenza.py` misura quanto il punteggio segue quelle etichette.
"""
import re
from datetime import date

BASE = 2
SOGLIA_RILEVANTE, SOGLIA_IMPORTANTE = 3, 4
INIZIO_TESTO = 400
GIORNI_SCADENZA = 30

_MOLTIPLICATORI = {"milion": 1e6, "million": 1e6, "mio": 1e6, "mln": 1e6, "m": 1e6, "miliard": 1e9, "billion": 1e9, "mila": 1e3}
_VALUTA = r"(?:€|eur\b|euro\b)"
_NUMERO = r"(\d{1,3}(?:[ .,\u00a0\u202f]\d{3})+|\d+(?:[.,]\d+)?)"
_SCALA = r"(?:\s*(milion|million|miliard|billion|mila|mio\b|mln\b|m\b)\w*)?"
_RE_IMPORTO = re.compile(rf"{_VALUTA}\s*{_NUMERO}{_SCALA}|{_NUMERO}{_SCALA}\s*(?:di |of )?{_VALUTA}", re.I)
_RE_SANZIONE = re.compile(r"\b(?:sanzion\w*|mult[ae]|multat[aoei]|ammend[ae]|fine[ds]?|penalt(?:y|ies))\b", re.I)
# Senza importo la parola non basta ("fine del lavoro", "la logica delle sanzioni"): serve chi è sanzionato.
_RE_SANZIONE_DECISA = re.compile(
    r"\b(?:sanziona(?:t[aoei])?|multa(?:t[aoei])|fine[sd]|(?:sanzion[ei]|mult[ae]|ammend[ae]) (?:a|ad|al|all[aeo]?|ai|agli|contro)|fine (?:on|against|for))\b", re.I)
_RE_SANZIONE_ASSENTE = re.compile(r"\b(?:no fines?|nessuna (?:sanzione|multa)|senza (?:sanzioni|multe))\b", re.I)

# "Act" è un segnale solo se la legge è nuova: non lo è il nome di una legge già
# in vigore ("Digital Services Act"), né il verbo ("the EU Must Act Now").
_NON_NUOVA = "".join(rf"(?<!\b{p} )" for p in (
    "digital services", "digital markets", "data governance", "the data", "eu data", "ai", "artificial intelligence",
    "cyber resilience", "online safety", "must", "should", "to"))

DECISIONE, PASSAGGIO = "Sentenza o decisione finale", "Passaggio intermedio di un procedimento"

# (segnale, punti, regex, solo nel titolo)
_SEGNALI = [
    ("Sorveglianza o strumenti intrusivi", 1, re.compile(
        r"\b(?:surveillance|surveils?|sorveglianza|spyware|facial recognition|riconoscimento facciale|biometric\w*|phone cracking"
        r"|cellebrite|europol|license plate|chat control|predictive policing|polizia predittiva)\b", re.I), False),
    ("Persone vulnerabili", 1, re.compile(
        r"\b(?:refugees?|rifugiat[io]|asylum|migrant[is]?|immigration|journalists?|giornalist[aei]|activists?|attivist[aei]"
        r"|minorenn[ei]|(?:un|do|tre|quattor|quin|se)dicenn[ei]|minor[ei] coinvolt[io])\b", re.I), False),
    ("Violenze gravi", 1, re.compile(
        r"\b(?:genocid\w*|atrocit\w*|war crimes?|crimin[ei] di guerra)\b", re.I), False),
    ("Riforma o nuova legge", 1, re.compile(
        rf"\b(?:reform|riforma|{_NON_NUOVA}(?-i:Acts?|ACT)|bill|disegno di legge|proposta di (?:regolamento|direttiva|legge)|bans?)\b", re.I), True),
    # Stato scritto da scraper_senato.py: la maggior parte dei testi depositati si ferma lì.
    ("Disegno di legge non ancora in esame", -2, re.compile(r"\bStato: (?:assegnato \(no esame\)|da assegn)", re.I), False),
    ("Procedimento di un'autorità", 1, re.compile(
        r"\b(?:designates|starts enforcing|preliminarily finds|in breach of|investigates|opens? (?:formal )?(?:proceedings|investigation|inquiry)"
        r"|(?:apre|avvia|avviat[ao]|aperta) (?:un[a']? ?)?(?:istruttoria|indagine|procediment\w+))\b", re.I), True),
    ("Attacco informatico in corso", 2, re.compile(
        r"\b(?:sfruttament[oi] attiv[oi]|sfruttat[aoei] attivamente|actively exploited|active exploitation"
        r"|exploited in the wild|zero-day|0-day)\b", re.I), True),
    ("Truffa in corso", 1, re.compile(r"\b(?:phishing|smishing|truff[ae]|falso rimborso)\b", re.I), True),
    ("Divieto o blocco", 1, re.compile(
        r"\b(?:divieto|vietat[aoei]|vieta|blocca(?:no|t[aoei])?|stop a[il]?|non può più|banned)\b", re.I), True),
    (DECISIONE, 1, re.compile(
        r"\b(?:sentenza|ruling|(?<!non-)judgment|settlement|condannat[ao]|strikes? down|struck down|(?:court|cjeu)(?=:)|veto(?:es|ed)?|signed into law"
        r"|court (?:strikes?|rules?|orders?|blocks?|finds?|confirms?|upholds?|says)"
        r"|(?:corte|tribunale|consulta|cassazione) (?:\w+ ){0,3}(?:vieta|condanna|ordina|boccia|annulla|stabilisce|conferma))\b", re.I), True),
    (PASSAGGIO, -1, re.compile(
        r"\b(?:advocate general|avvocat[oa] generale|green lights?|class action|complaints?|lawsuits?|sues|reclam[oi]|ricors[oi]"
        r"|amicus|hearing|udienza|rinviat[ao])\b", re.I), True),
    ("Report o ricerca", 1, re.compile(
        r"\b(?:new report|report(?=:)|report (?:finds|shows|reveals|exposes)|(?:nuovo )?rapporto(?=:)|(?<!tenders: )study|studio(?=:)"
        r"|nuov[ao] (?:studio|ricerca|rapporto)|new (?:study|research)|inchiesta|findings|nostre indagini)\b", re.I), True),
    ("Appello o campagna", 1, re.compile(
        r"\b(?:petition|petizione|sign (?:the|our)|firma (?:la|ora|l')|take action|call to action|urges?|demands?|calls? on"
        r"|(?:launch\w*|lancia\w*) (?:\w+ ){0,3}(?:campaign|campagna))\b", re.I), True),
    ("Riflessione o curiosità", -1, re.compile(
        r"\?\W*$|^(?:why|how|what|when|perch[eé]|come|cosa|quando)\b|\b(?:interview|intervista|riflession[ei]|explained|spiegat[ao])\b",
        re.I), True),
    ("Informativo o promozionale", -1, re.compile(
        r"\b(?:podcast|annual report|rapporto annuale|relazione annuale|review 20\d\d|edri-gram|newsletter|webinar|workshop|vademecum"
        r"|consigli|suggerimenti|challenge|elett[oa]|audizione|faq|agenda"
        r"|effector|reflections|sintesi riepilogativa|seminario|convegno|conference|summit|forum|festival"
        r"|open letter|lettera aperta|alternative report|means for you|need to know|now what)\b", re.I), True),
]


def importo_sanzione(testo: str) -> float | None:
    """Importo in euro più alto citato nel testo, se il testo parla di una sanzione
    decisa: 0 se l'importo non è indicato, None se non c'è una sanzione."""
    if not _RE_SANZIONE.search(testo) or _RE_SANZIONE_ASSENTE.search(testo):
        return None
    importi = []
    for m in _RE_IMPORTO.finditer(testo):
        numero, scala = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
        numero = re.sub(r"[ \u00a0\u202f]", "", numero)
        if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", numero):
            numero = re.sub(r"[.,]", "", numero)
        importi.append(float(numero.replace(",", ".")) * _MOLTIPLICATORI.get((scala or "").lower(), 1))
    if importi:
        return max(importi)
    return 0.0 if _RE_SANZIONE_DECISA.search(testo) else None


def _punti_sanzione(importo: float, ong: bool) -> tuple[int, str]:
    """Ogni sanzione è rilevante (almeno 3), per scelta di chi valuta le notizie. Sotto i
    5 milioni non si somma al punto dell'ONG: da sola non basta per arrivare a 4."""
    if importo >= 100e6:
        return 2, "Sanzione oltre 100 milioni"
    if importo >= 5e6:
        return 1, "Sanzione oltre 5 milioni"
    return 0 if ong else 1, "Sanzione sotto i 5 milioni" if importo else "Sanzione di importo non indicato"


def valuta_urgenza(titolo: str, testo: str, ong: bool = False, scadenza: str = "",
                   oggi: date | None = None) -> tuple[int, str]:
    """(punteggio 1-5, segnali scattati con i punti). `ong`: pubblicata da un'ONG
    su un tema specifico; se tocca solo il tema ampio il bonus non vale."""
    # Le newsletter del Garante contengono più notizie: l'inizio non riguarda il titolo.
    corpo = "" if testo.startswith("NEWSLETTER N.") else testo.removeprefix(titolo)[:INIZIO_TESTO]
    insieme = f"{titolo}\n{corpo}"
    segnali = [("ONG su un tema specifico", 1)] if ong else []
    if (importo := importo_sanzione(titolo)) is not None:
        punti, nome = _punti_sanzione(importo, ong)
        segnali.append((nome, punti))
    for nome, punti, regex, solo_titolo in _SEGNALI:
        trovato = regex.search(titolo if solo_titolo else insieme)
        if trovato:
            segnali.append((f"{nome}: «{trovato.group(0).lower()}»", punti))
    # La conclusione di un procedimento conta più del reclamo o della causa citati accanto.
    nomi = " ".join(n for n, _ in segnali)
    if any(x in nomi for x in (DECISIONE, "Procedimento di un'autorità", "Sanzione")):
        segnali = [s for s in segnali if not s[0].startswith(PASSAGGIO)]
    if scadenza:
        giorni = (date.fromisoformat(scadenza) - (oggi or date.today())).days
        if giorni >= 0:
            segnali.append((f"Scade il {date.fromisoformat(scadenza):%d/%m/%Y}", 2 if giorni <= GIORNI_SCADENZA else 1))
    totale = min(5, max(1, BASE + sum(p for _, p in segnali)))
    return totale, " · ".join(f"{nome} ({punti:+d})" for nome, punti in segnali)
