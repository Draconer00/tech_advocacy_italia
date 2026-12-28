import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from nlp.deduplication import deduplica_dataframe
from nlp.text_analysis import assegna_geografia, classifica_geografia, estrai_acronimi
from scrapers.scraper_gpdp import estrai_data_pubblicazione


@pytest.mark.parametrize("titolo, testo, attesa", [
    ("Telemarketing", "NEWSLETTER N. 551 dell'11 settembre 2026 Privacy", "2026-09-11"),
    ("Telemarketing", "NEWSLETTER N. 558 del 10 dicembre 2026 Attenti", "2026-12-10"),
    ("Metadati", "Dall'8 gennaio 2027 i datori... Roma, 22 dicembre 2026", "2026-12-22"),
    ("Provvedimento del 17 aprile 2026", "rimosso", "2026-04-17"),
    ("FAQ", "Visto il provvedimento del 6 giugno 2024", ""),  # data citata, non di pubblicazione
    ("FAQ", "Roma, 31 febbraio 2026", ""),
])
def test_data_garante(titolo, testo, attesa):
    assert estrai_data_pubblicazione(titolo, testo) == attesa


@pytest.mark.parametrize("testo, riserva, attesa", [
    ("Elezioni Usa, cosa cambia", "Italia", "USA / Internazionale"),
    ("La usa il 43% degli studenti: è una causa persa", "Italia", "Italia"),
    ("La causa è chiusa, un indiano", "Italia", "Asia"),
    ("La causa è chiusa, accusato il gestore", "Italia", "Italia"),
    ("Tell us what you think", "Europa", "Europa"),
    ("The US Congress and US courts, unlike the EU", "Europa", "USA / Internazionale"),
    ("L'Italia recepisce la direttiva europea", "Italia", "Italia"),
])
def test_geografia_testo(testo, riserva, attesa):
    assert classifica_geografia(testo, riserva) == attesa


def test_geografia_istituzioni():
    df = pd.DataFrame({"testo_completo": ["Stati Uniti", "x"]})
    assert assegna_geografia(df, "Italia").tolist() == ["Italia", "Italia"]
    df["serie"] = ["Unione Europea", "Corte Costituzionale"]
    assert assegna_geografia(df, None).tolist() == ["Europa", "Italia"]


def test_acronimi():
    assert estrai_acronimi("Un tecnico amico, necessari i dati") == []
    assert [a.split(" || ")[0] for a in estrai_acronimi("Multa ICO, AI Act ed eIDAS")] == ["AI ACT", "EIDAS", "ICO"]


def test_deduplica():
    df = pd.DataFrame(
        [("u1", "a", "Determina 1", ""), ("u2", "b", "Determina 2", ""),  # atti simili ma distinti
         ("u3", "c", "Ciao", "Salut"), ("u3", "d", "Salut", "Salut"),  # vince la tradotta
         ("u4", "e", "v1", ""), ("u4", "f", "v2", ""),  # vince l'ultima
         (None, "g", "x", ""), (None, "h", "y", "")],
        columns=["url", "hash_contenuto", "titolo", "titolo_originale"])
    assert deduplica_dataframe(df)["hash_contenuto"].tolist() == ["a", "b", "c", "f", "g", "h"]
