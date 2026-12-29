"""Scadenze delle consultazioni: stato, proroghe, chiusure anticipate, date nel testo."""
import sys
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

RADICE = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RADICE / "app"), str(RADICE)]
import consultazioni as C

OGGI = date(2027, 1, 10)


def verifiche(*righe):
    return pd.DataFrame(righe, columns=["data_verifica", "url", "scadenza"]).assign(titolo="T")


def stato(v):
    return C.stato_portale(v, OGGI).set_index("url")


def test_proroga_e_chiusura_prima_del_termine():
    s = stato(verifiche(("2027-01-08T02:00", "a", "2027-01-15"), ("2027-01-08T02:00", "b", "2027-01-20"),
                        ("2027-01-09T02:00", "a", "2027-01-18")))
    assert s.at["a", "stato"] == C.APERTA and "prima era il 15/01/2027" in s.at["a", "nota"]
    assert s.at["b", "stato"] == C.RITIRATA and s.at["b", "chiusa"] == date(2027, 1, 9)


def test_scaduta_regolarmente_non_e_una_chiusura_anticipata():
    s = stato(verifiche(("2027-01-08T02:00", "a", "2027-01-08"), ("2027-01-09T02:00", "b", "2027-01-10")))
    assert s.at["a", "stato"] == C.SCADUTA and s.at["a", "nota"] == ""
    assert s.at["b", "stato"] == C.APERTA  # l'ultimo giorno si può ancora partecipare


@pytest.mark.parametrize("testo, atteso", [
    ("The consultation is open until 8 January 2027 22:00 (CET)", date(2027, 1, 8)),
    ("draft guidelines for stakeholder feedback until 8 January", date(2027, 1, 8)),
    ("The deadline for responding is 26 June 2027", date(2027, 6, 26)),
    ("the Commission is required to evaluate the DSA by 17 November 2027", None),
    ("The consultation ran until 3 June 2026", None),
    ("The survey is open until 31 June 2027", None),
])
def test_scadenza_nel_testo(testo, atteso):
    assert C.scadenza_nel_testo(testo, date(2026, 12, 2)) == atteso


def test_elenco_separa_in_tema_altre_e_chiuse():
    v = verifiche(("2027-01-09T02:00", "a", "2027-01-15"), ("2027-01-09T02:00", "pesca", "2027-01-12"),
                  ("2027-01-01T02:00", "vecchia", "2027-01-05"))
    dg = {"sottofonte": C.FONTE_TESTO, "data": date(2026, 12, 2), "temi": "Intelligenza Artificiale"}
    notizie = pd.DataFrame([
        {"url": "a", "titolo": "Consultazione UE fino al 15/01/2027: Equità digitale", "testo": "", "temi": "Privacy e Dati", "sottofonte": "", "data": None},
        {"url": "vecchia", "titolo": "Consultazione UE fino al 05/01/2027: Altra", "testo": "", "temi": "", "sottofonte": "", "data": None},
        {"url": "c", "titolo": "Consultation on AI", "testo": "The consultation is open until 20 January 2027", **dg},
        {"url": "d", "titolo": "EU ban starts to apply", "testo": "guidelines for feedback until 20 January 2027", **dg}])
    aperte, chiuse, altre = C.elenco(v, notizie, OGGI)
    assert aperte.url.tolist() == ["a", "c"] and aperte.origine.tolist() == ["fonte", "testo"]
    assert aperte.titolo[0] == "Equità digitale"
    assert chiuse.url.tolist() == ["vecchia"] and altre.url.tolist() == ["pesca"]


def test_senza_dati_non_si_rompe():
    vuote = pd.DataFrame(columns=["url", "titolo", "testo", "temi", "sottofonte", "data"])
    assert all(d.empty for d in C.elenco(verifiche(), vuote, OGGI)) and C.ultima_verifica(verifiche()) is None
