"""
Traduzione in italiano con modelli Opus-MT eseguiti in locale (Helsinki-NLP).

Sostituisce Google Translate, che dal 2026-09 risponde 429 anche dalla CI. I
modelli sono gratuiti, senza limiti di richieste e deterministici: lo stesso
testo produce sempre la stessa traduzione.
"""
import html
import re

from utils.logger_config import setup_logger

logger = setup_logger(__name__)

# lingua: (modello, prefisso richiesto dai modelli multilingua)
MODELLI = {
    "en": ("Helsinki-NLP/opus-mt-en-it", ""),
    "de": ("Helsinki-NLP/opus-mt-de-it", ""),
    "fr": ("Helsinki-NLP/opus-mt-itc-itc", ">>ita<< "),
}
MAX_CARATTERI = 5000
_FINE_FRASE = re.compile(r"(?<=[.!?…])\s+|\n+")
_caricati: dict = {}

# I modelli sbagliano su apostrofi tipografici ("won’t" -> "ha vinto"), sigle
# locali e forme di genere tedesche ("Nutzer*innen"): si uniformano prima.
_TIPOGRAFIA = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "„": '"', "«": '"', "»": '"',
                             "\xa0": " ", "\u202f": " ", "\xad": None, "\u2011": "-", "–": "-", "—": "-", "|": "."})
_SOSTITUZIONI = {
    "de": [(re.compile(r"\bKI\b"), "AI"), (re.compile(r"(?<=\w)[*:_](?=innen\b|in\b)"), ""),
           (re.compile(r"\bDSGVO\b"), "GDPR")],
    "fr": [(re.compile(r"\bRGPD\b"), "GDPR"), (re.compile(r"\bIA\b"), "AI")],
}


def _normalizza(testo: str, lingua: str) -> str:
    testo = html.unescape(testo).translate(_TIPOGRAFIA)
    for regex, nuovo in _SOSTITUZIONI.get(lingua, []):
        testo = regex.sub(nuovo, testo)
    return testo


def _carica(lingua: str):
    if lingua not in _caricati:
        from transformers import MarianMTModel, MarianTokenizer  # pesante: solo se serve
        nome, prefisso = MODELLI[lingua]
        logger.info("Caricamento modello di traduzione: %s", nome)
        modello = MarianMTModel.from_pretrained(nome).eval()
        modello.generation_config.max_length = None  # vale max_new_tokens
        _caricati[lingua] = (MarianTokenizer.from_pretrained(nome), modello, prefisso)
    return _caricati[lingua]


def traduci_in_italiano(testo: str, lingua: str) -> str:
    """Traduce frase per frase. Se la traduzione non riesce restituisce il testo
    originale e lo segnala nei log: un documento non va mai perso per questo."""
    if not testo or lingua == "it":
        return testo
    if lingua not in MODELLI:
        logger.warning("Nessun modello di traduzione per la lingua '%s': testo originale", lingua)
        return testo
    try:
        import torch
        tokenizer, modello, prefisso = _carica(lingua)
        frasi = [f.strip() for f in _FINE_FRASE.split(_normalizza(testo[:MAX_CARATTERI], lingua)) if f.strip()]
        tradotte = []
        for i in range(0, len(frasi), 8):
            lotto = tokenizer([prefisso + f for f in frasi[i:i + 8]],
                              return_tensors="pt", padding=True, truncation=True, max_length=512)
            with torch.inference_mode():
                uscita = modello.generate(**lotto, num_beams=4, max_new_tokens=400)
            tradotte += tokenizer.batch_decode(uscita, skip_special_tokens=True)
        return " ".join(tradotte).strip() or testo
    except Exception as e:
        logger.warning("Traduzione %s→it non riuscita, testo originale: %s", lingua, e)
        return testo
