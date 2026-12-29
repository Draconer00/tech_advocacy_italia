"""Segnali: cosa si raccoglie, come si confronta con le notizie, come si mostra."""
import csv
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

RADICE = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RADICE / "app"), str(RADICE)]

import dati
import tema
import viste
from nlp import segnali
from scrapers import scraper_segnali as S

OGGI = datetime.now(timezone.utc)
BLUESKY = {"nome": "Ada", "tipo": "bluesky", "indirizzo": "ada.test", "lingua": "it", "filtro_rilevanza": "si"}


def _post(testo, giorni_fa=1, **extra):
    return {"post": {"author": {"handle": "ada.test", "labels": extra.pop("labels", [])}, "uri": "at://x/app.bsky.feed.post/abc",
                     "record": {"text": testo, "createdAt": (OGGI - timedelta(days=giorni_fa)).isoformat()},
                     "embed": extra.pop("embed", None)}, **extra}


def _raccogli(monkeypatch, *elementi, persona=BLUESKY):
    monkeypatch.setattr(S, "carica_persone", lambda: [persona])
    monkeypatch.setattr(S, "scarica_feed", lambda fonti: {})
    monkeypatch.setattr(S, "scarica_json", lambda *a, **k: {"feed": list(elementi)})
    monkeypatch.setattr(S, "traduci_in_italiano", lambda t, lingua: f"IT {t}")
    return S.scarica_segnali()


def test_si_salvano_solo_i_post_propri_recenti_e_in_tema(monkeypatch):
    trovati = _raccogli(monkeypatch,
                        _post("Il Garante privacy blocca un chatbot di intelligenza artificiale"),
                        _post("Oggi piove e non ho voglia di uscire"),
                        _post("Il ransomware ricondiviso", reason={}),
                        _post("Una risposta sul ransomware", reply={}),
                        _post("Vecchio ransomware per la sanità", giorni_fa=40))
    assert [d["titolo"] for d in trovati] == ["Il Garante privacy blocca un chatbot di intelligenza artificiale"]
    assert trovati[0]["url"] == "https://bsky.app/profile/ada.test/post/abc"
    assert trovati[0]["titolo_originale"] == ""


def test_il_testo_originale_resta_accanto_alla_traduzione(monkeypatch):
    scheda = {"external": {"title": "Spyware found", "uri": "https://es.test/a"}}
    d = _raccogli(monkeypatch, _post("This is the spyware that was on the App Store", embed=scheda))[0]
    assert d["testo_originale"] == "This is the spyware that was on the App Store Spyware found"
    assert d["titolo"].startswith("IT ") and d["link_citato"] == "https://es.test/a"


def test_chi_non_vuole_essere_letto_senza_accesso_viene_saltato(monkeypatch):
    assert _raccogli(monkeypatch, _post("Un ransomware", labels=[{"val": "!no-unauthenticated"}])) == []


def test_bluesky_che_non_risponde_non_ferma_la_raccolta(monkeypatch):
    monkeypatch.setattr(S, "scarica_json", lambda *a, **k: None)
    assert S._da_bluesky(BLUESKY, OGGI) == []


@pytest.mark.parametrize("testo, attesa", [("The ban on the use of AI is here", "en"), ("La legge che vieta il riconoscimento", "it"),
                                           ("Ransomware", "de")])
def test_lingua_dal_testo(testo, attesa):
    assert S.lingua_di(testo, "de") == attesa


class _Modello:
    """Vettori uguali per chi parla di Paragon, ortogonali per gli altri."""
    def encode(self, testi, **_):
        return np.array([[1.0, 0.0] if "Paragon" in t else [0.0, 1.0] for t in testi])


def test_la_prima_notizia_decide_se_il_segnale_e_in_anticipo():
    notizie = [("Paragon vende Graphite alla polizia", "2026-12-12"), ("Graphite, Paragon vende ancora", "2026-12-15"),
               ("Bilancio comunale approvato", "2026-12-12")] + [(f"Notizia{i} qualunque{i}", "2026-12-12") for i in range(300)]
    df = pd.DataFrame([{"url": t, "titolo": t, "testo_completo": t, "data": d, "origine": "feeds", "editore": "Testata"}
                       for t, d in notizie])
    s = pd.DataFrame([{"url": "s", "titolo": "Paragon vende Graphite", "testo_completo": "", "persona": "Ada",
                       "data_pubblicazione": "2026-12-10T23:00:00Z"}])
    trovate = segnali.collega_notizie(s, df, _Modello())[0]
    assert [n["giorni"] for n in trovate] == [2, 5]
    assert segnali.collega_notizie(s, df.iloc[2:], _Modello()) == [[]]


def _riga(**extra):
    return {"tipo_contenuto": "bluesky", "titolo": "Ciao", "titolo_originale": "", "testo_originale": "", "testo_completo": "Ciao",
            "temi_rilevati": "Sorveglianza", "notizie": [], "url": "https://es.test/p", "link_citato": "", "persona": "Ada",
            "data": date.today(), "quando": pd.Timestamp.now(tz="UTC"), **extra}


def test_la_scheda_dice_che_non_e_verificato_e_non_ha_urgenza():
    html = tema.scheda_segnale(_riga(titolo="<script>x", testo_completo="<script>x"))
    assert "Non verificato" in html and "Urgenza" not in html and "<script>" not in html


@pytest.mark.parametrize("giorni, frase", [(3, "3 giorni dopo"), (0, "lo stesso giorno"), (-1, "già uscita 1 giorno prima")])
def test_la_scheda_dice_quando_e_uscita_la_notizia(giorni, frase):
    n = {"url": "https://es.test/n", "titolo": "N", "fonte": "F", "giorni": giorni}
    assert frase in tema.scheda_segnale(_riga(notizie=[n]))


def test_al_massimo_tre_schede_a_persona_e_gli_altri_in_tabella():
    persone = pd.DataFrame([{"nome": "Ada", "ruolo": "R", "motivo": "M", "pagina": "https://es.test"}])
    blocchi = viste.vista_segnali(pd.DataFrame([_riga(url=f"https://es.test/{i}") for i in range(5)]), persone, date.today())
    assert blocchi[0].html.count("<article") == 3
    assert len(blocchi[1].blocchi[0].df) == 2


def test_senza_segnali_la_pagina_si_apre(monkeypatch, tmp_path):
    monkeypatch.setattr(dati, "CARTELLA_PROCESSED", str(tmp_path))
    assert viste.vista_segnali(dati.carica_segnali(), dati.carica_persone_segnali(), date.today())


def test_il_registro_dichiara_ruolo_e_motivo_di_ogni_persona():
    with open(RADICE / "data" / "utils" / "segnali.csv", encoding="utf-8") as f:
        righe = list(csv.DictReader(f))
    assert len({r["nome"] for r in righe}) == len(righe)
    for r in righe:
        assert r["ruolo"] and r["motivo"] and r["pagina"].startswith("https://") and r["tipo"] in ("rss", "bluesky")


def test_i_segnali_non_entrano_tra_le_notizie():
    assert not segnali.OUTPUT.endswith("_analyzed.csv")
    assert not any("segnali" in f[0] for f in dati.FONTI_UNIFICATE)
