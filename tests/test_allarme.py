import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path[:0] = [str(Path(__file__).resolve().parent.parent), str(Path(__file__).resolve().parent.parent / "app")]
import dati
from nlp.allarme import valuta_allarme


@pytest.mark.parametrize("titolo, testo, temi, livello, motivo", [
    ("Telemarketing: sanzione di 30mila euro", "", "Privacy e Dati", 3, "Sanzione: «sanzione»"),
    ("Norwegian DPA fines Xandr", "", "Privacy e Dati", 3, "Sanzione: «fines»"),
    ("Garante, le sue regole alla fine dell'anno", "", "Privacy e Dati", 1, ""),  # "sue", "fine" italiani
    ("Social media ban exposes children", "", "Minori", 2, "Divieto in discussione: «ban»"),
    ("Un caso", "Il Garante ha disposto una multa", "Privacy e Dati", 2, "Sanzione: «multa»"),
    ("Smart toys", "NEWSLETTER N. 558 sanzione a un'altra società", "Minori", 1, ""),
    ("Sanzione disciplinare a un calciatore", "", "", 1, ""),  # fuori tema
])
def test_allarme(titolo, testo, temi, livello, motivo):
    assert valuta_allarme(titolo, testo, temi) == (livello, motivo)


def test_le_correzioni_prevalgono(monkeypatch):
    fb = pd.DataFrame({
        "titolo": ["A", "A", "B", "C"], "errore_segnalato": [True, True, True, False],
        "livello_allarme": [1, 1, 2, 1], "livello_allarme_corretto": [2, 5, 2, 3],
        "categoria_corretta": ["Non modificato", "Non modificato", "Europa", "Asia"]})
    monkeypatch.setattr(dati, "load_feedback", lambda p: fb)
    df = pd.DataFrame({"titolo": ["A", "B", "C"], "livello_allarme": [1, 2, 1],
                       "allarme_motivo": ["", "x", ""], "ambito_geografico": ["Italia"] * 3})
    out = dati._applica_correzioni(df)
    assert out["livello_allarme"].tolist() == [3, 2, 1]  # l'ultima vince, massimo 3
    assert out["allarme_motivo"].tolist() == ["Corretto a mano", "x", ""]
    assert out["ambito_geografico"].tolist() == ["Italia", "Europa", "Italia"]
