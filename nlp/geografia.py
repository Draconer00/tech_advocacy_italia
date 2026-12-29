"""
Luoghi citati in un testo, per area. Solo parole intere: "usa" dentro "causa" non conta.
"""
import re

RE_AREE = {
    "Italia": re.compile(
        r"\b(italia|italian[aoie]?|italy|roma|milano|agcom|agid|garante (?:della |per la )?privacy"
        r"|palazzo chigi)\b", re.I),
    "Europa": re.compile(
        r"\b(ue|eu|europ\w+|bruxelles|brussels|edpb|edps|cnil|irlanda|ireland|irish|lussemburgo"
        r"|francia|france|frances[ei]|french|germania|germany|tedesc\w+|german|spagna|spain"
        r"|regno unito|uk|britannic\w+|britain|british|england|london|londra)\b", re.I),
    "USA / Internazionale": re.compile(
        r"\b(stati uniti|united states|american\w*|america|statunitens\w+|california\w*"
        r"|washington|new york|texas|silicon valley|oltreoceano|casa bianca|white house|trump"
        r"|canad\w+|brasil\w*|brazil\w*|afric\w+|australia\w*)\b", re.I),
    "Asia": re.compile(
        r"\b(cina|cines[ei]|china|chinese|giappon\w+|japan\w*|india|indian[aoie]?|corea\w*|korea\w*|asia\w*)\b",
        re.I),
}
# Maiuscole obbligatorie: "usa" in italiano è un verbo, "us" in inglese un pronome.
_RE_US = re.compile(r"\b(?:USA?\b|Usa\b|U\.S\.)")


def conta_luoghi(testo: str) -> dict[str, int]:
    """Quante volte il testo cita ogni area."""
    testo = str(testo)
    citazioni = {area: len(r.findall(testo)) for area, r in RE_AREE.items()}
    citazioni["USA / Internazionale"] += len(_RE_US.findall(testo))
    return citazioni


def classifica_geografia(testo: str, predefinita: str = "Italia") -> str:
    """Area più citata nel testo; a parità, o senza citazioni, l'area della fonte."""
    citazioni = conta_luoghi(testo)
    massimo = max(citazioni.values())
    if citazioni.get(predefinita, 0) == massimo:
        return predefinita
    return next(area for area, n in citazioni.items() if n == massimo)
