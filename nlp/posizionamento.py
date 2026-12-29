"""
Posizione di un articolo sui due assi della mappa delle ONG, misurata solo sul testo.

- Italia-Mondo: (luoghi del resto del mondo - luoghi italiani) / luoghi citati. Da -1 a 1; 0 è l'Europa.
- Tecnico-Legale: (parole giuridiche - parole tecniche) / (parole trovate + 1). Da -1 a 1;
  il +1 evita che una sola parola porti un articolo all'estremo.

Un articolo che non cita luoghi, o che non contiene nessuna delle parole, non ha un valore
su quell'asse: non si usa un ripiego. Le parole sono cercate intere, in italiano, inglese e
tedesco. Verifica delle parole: NLP_IMPROVEMENTS.md, "Positioning map".
"""
import re

from nlp.geografia import conta_luoghi

_GIURIDICHE = r"""
law|laws|lawsuits?|lawmakers?|legal(?:ly)?|legislat\w+|bills?|courts?|judges?|judge?ments?|rulings?|ruled
|sued?|sues|suing|complaints?|appeal(?:s|ed)?|fines|fined|regulat(?:ion|ions|or|ors|ory)|directive|enforcement
|authorit(?:y|ies)|dpas?|gdpr|dsgvo|ai\ act|digital\ services\ act|digital\ markets\ act|digital\ fairness\ act|dsa|dma
|parliament|congress|senate|council|statut\w+|subpoenas?|warrants?|redress|unlawful|illegal(?:ly)?|infring\w+
|breach(?:es|ing)?\ of|proposal|submission|consultation
|[\w-]*gesetz\w*|gericht\w*|klage\w*
|legge|leggi|decreto|normativ\w+|regolament\w+|sentenz\w+|tribunal\w+|corte|giudic\w+|ricors\w+|reclam\w+
|sanzion\w+|multa|multe|multat\w+|parlament\w+|camera\ dei\ deputati|governo|giustizia|provvediment\w+
"""
_TECNICHE = r"""
algorit\w+|software|hardware|malware|spyware|phishing|exploits?|vulnerabilit\w+|hack\w*|cybersecurity|encrypt\w+
|end-to-end|e2ee|open\ source|source\ code|apis?|neural|machine\ learning|deep\ learning|llms?|language\ models?
|chatgpt|chatbots?|generative|deepfakes?|datasets?|training\ data|biometri\w+|facial\ recognition
|license\ plate\ readers?|alprs?|cameras|sensors?|tracking|tracker\w*|fingerprinting|cookies?|browsers?|scraping
|servers?|data\ cent(?:er|re)s?|protocols?|interoperab\w+|technical|automated|scoring|computer|devices?|apps?
|bluetooth|vpns?
|gesichtserkennung|ki-(?!\w*gesetz)\w+
|crittografi\w+|cifratur\w+|riconoscimento\ facciale|telecamer\w+
"""
_RE_GIURIDICHE, _RE_TECNICHE = (re.compile(rf"(?<!\w)(?:{p})(?!\w)", re.I | re.X) for p in (_GIURIDICHE, _TECNICHE))
# Chiusura aggiunta dai feed WordPress: ripete titolo e nome della ONG ("...The Good Lobby
# Italia"), che non dicono di quali luoghi parla l'articolo.
_RE_CHIUSURA = re.compile(r"The post\s.{0,400}?(?:appeared first|first appeared) on\s.*$", re.S)


def pulisci(testo: str, ong: str = "") -> str:
    """Testo senza chiusura del feed e senza il nome della ONG che lo pubblica."""
    testo = _RE_CHIUSURA.sub("", str(testo))
    nome = re.sub(r"\s*\(.*\)", "", ong).strip()
    return re.sub(re.escape(nome), " ", testo, flags=re.I) if nome else testo


def misura(testo: str) -> dict:
    """{mondo, legale: valore o None, luoghi: {area: n}, giuridiche, tecniche: [parole trovate]}."""
    luoghi = {a: n for a, n in conta_luoghi(testo).items() if n}
    resto = luoghi.get("USA / Internazionale", 0) + luoghi.get("Asia", 0)
    giuridiche, tecniche = ([p.lower() for p in r.findall(testo)] for r in (_RE_GIURIDICHE, _RE_TECNICHE))
    g, t = len(giuridiche), len(tecniche)
    return {"mondo": (resto - luoghi.get("Italia", 0)) / sum(luoghi.values()) if luoghi else None,
            "legale": (g - t) / (g + t + 1) if g + t else None,
            "luoghi": luoghi, "giuridiche": giuridiche, "tecniche": tecniche}
