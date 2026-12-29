"""
Regole di scarto: quali documenti restano fuori dalla dashboard, e perché.

Nessun documento viene cancellato: il motivo finisce nella colonna motivo_scarto
e l'elenco è consultabile nella scheda Metodo. Le regole vengono dalle 98 notizie
etichettate a mano il 2026-12-28 (data/utils/etichette_2026-12.csv).
"""
import re

# Fuori dai criteri del radar: testate autorevoli e indipendenti, ONG, istituzioni,
# analisi di professionisti. GNews è stato tolto del tutto. I documenti già raccolti restano in archivio.
FONTI_ESCLUSE = {
    "Punto Informatico",      # molte offerte commerciali
    "Corriere Comunicazioni", "Data Manager Online", "Innovation Post", "StartupItalia",  # stampa d'impresa
}

_REGOLE = {
    "Auguri o promozione": re.compile(
        r"\b(?:buone feste|buon natale|auguri|black friday|sotto l.alb?ero|scont[oi]|coupon"
        r"|offert[ae] (?:speciale|lancio)|a (?:soli|partire da) \d+|\d+ ?€ al mese)\b", re.I),
    "Offerta di lavoro": re.compile(
        r"\b(?:job (?:opening|offer|vacancy)|we.re hiring|stellenausschreibung|cerchiamo personale)\b", re.I),
    "Atto formale": re.compile(
        r"\b(?:ordre du jour|ordine del giorno|co\.re\.com\.|tabelle relative al pluralismo|determina \d+/\d+/(?:dda|dtc|drs))"
        r"|^(?:decisione see|rettifica)\b", re.I),
}


def motivo_scarto(titolo: str, temi: str, testata: str = "") -> str:
    """Motivo per cui il documento non va mostrato, o "" se va mostrato."""
    if testata in FONTI_ESCLUSE:
        return "Fonte esclusa"
    for motivo, regex in _REGOLE.items():
        if regex.search(titolo):
            return motivo
    return "" if temi else "Fuori dai temi del radar"
