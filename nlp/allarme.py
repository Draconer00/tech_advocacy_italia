"""
Livello di allarme a regole: 1 (ordinario), 2 (da seguire), 3 (alto).

Ogni livello sopra 1 porta con sé il motivo e la parola che l'ha fatto scattare,
così chi legge può verificarlo. Sostituisce un classificatore addestrato su 10
esempi, meno accurato che rispondere sempre allo stesso modo.

  3  segnale forte (sanzione, violazione di dati, divieto, azione legale) nel titolo
  2  segnale forte solo a inizio testo, oppure segnale medio (consultazione,
     nuove regole, divieto in discussione) nel titolo
  1  tutto il resto, e i documenti che non toccano nessun tema del radar
"""
import re

_FORTI = {
    "Sanzione": r"sanzion(?:e|i|a|ano|at[aoei]|are)|mult[ae]|multat[aoei]|ammend[ae]|fined|fines|fine of|penalt(?:y|ies)",
    "Violazione di dati": r"data breach(?:es)?|data leaks?|violazion[ei] (?:dei|di) dati|(?:fuga|furto) di dati"
                          r"|dati (?:rubati|trafugati|esposti)|attacc(?:o|hi) (?:hacker|informatic[oi]|ransomware)",
    "Divieto o blocco": r"divieto|divieti|viet(?:a|ano|at[aoei])|blocca(?:no|t[aoei])?|banned",
    "Azione legale": r"sentenza|condann(?:a|e|at[aoei])|ricors[oi]|class action|denunci(?:a|ano|at[aoei])"
                     r"|lawsuits?|sues|sued|court|ruling|complaints?",
}
_MEDI = {
    "Divieto in discussione": r"bans?",
    "Consultazione": r"consultazion[ei]|consultations?|call for evidence|petizion[ei]|petitions?"
                     r"|letter[ae] apert[ae]|open letter",
    "Nuove regole": r"entra(?:no)? in vigore|approva(?:no|t[aoei])?|adotta(?:no|t[aoei])?|adopt(?:s|ed)"
                    r"|decret[oi]|disegno di legge|linee guida|guidelines",
}
_RE_FORTI = {m: re.compile(rf"\b(?:{r})\b", re.I) for m, r in _FORTI.items()}
_RE_MEDI = {m: re.compile(rf"\b(?:{r})\b", re.I) for m, r in _MEDI.items()}
INIZIO_TESTO = 600


def _cerca(regole: dict, testo: str) -> str:
    for motivo, regex in regole.items():
        trovato = regex.search(testo)
        if trovato:
            return f"{motivo}: «{trovato.group(0).lower()}»"
    return ""


def valuta_allarme(titolo: str, testo: str, temi: str) -> tuple[int, str]:
    """(livello, motivo). `temi` è la colonna temi_rilevati: vuota = fuori tema."""
    if not temi:
        return 1, ""
    if motivo := _cerca(_RE_FORTI, titolo):
        return 3, motivo
    # Le newsletter del Garante contengono più notizie: l'inizio non riguarda il titolo.
    inizio = "" if testo.startswith("NEWSLETTER N.") else testo[:INIZIO_TESTO]
    motivo = _cerca(_RE_FORTI, inizio) or _cerca(_RE_MEDI, titolo)
    return (2, motivo) if motivo else (1, "")
