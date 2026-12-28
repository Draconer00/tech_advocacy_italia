import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scrapers.scraper_feeds import e_rilevante
from utils import traduzione


@pytest.mark.parametrize("testo, lingua, atteso", [
    ("Dozens of data brokers broke the law", "en", True),
    ("Wie Datenschutzbehörden mit der KI-Flut umgehen", "de", True),
    ("The problem with crop-based jet fuel, he said", "en", False),  # "ai" solo a parola intera
    ("Nuove regole sulla privacy", "it", True),
])
def test_filtro_sul_testo_originale(testo, lingua, atteso):
    assert e_rilevante(testo, lingua) is atteso


def test_normalizzazione():
    assert traduzione._normalizza("won’t&nbsp;honor", "en") == "won't honor"
    assert traduzione._normalizza("Nutzer*innen und KI-Flut", "de") == "Nutzerinnen und AI-Flut"


def test_senza_traduzione_resta_l_originale(monkeypatch):
    def guasto(lingua):
        raise OSError("modello non scaricabile")
    monkeypatch.setattr(traduzione, "_carica", guasto)
    assert traduzione.traduci_in_italiano("Hello", "en") == "Hello"
    assert traduzione.traduci_in_italiano("Hola", "es") == "Hola"
