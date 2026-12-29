import json
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path[:0] = [str(Path(__file__).resolve().parent.parent), str(Path(__file__).resolve().parent.parent / "app")]
import dati
import tema
import viste as V
from utils import legami_ricerca as lr

NOYB, EDRI, HERMES = "Noyb (Privacy UE)", "EDRi (Europa)", "Hermes Center"


def _affine(ong, s):
    return {"ong": ong, "motivo": "affine", "titolo": "doc", "url": "https://x", "tema": "Privacy e Dati", "somiglianza": s}


def _df():
    legami = [[{"ong": NOYB, "motivo": "cita"}, _affine(NOYB, .7)], [_affine(EDRI, .9)], [{"ong": EDRI, "motivo": "cita"}], []]
    return pd.DataFrame({"url": list("abcd"), "titolo": list("ABCD"), "rivista": "R", "autori": "X", "temi": "Privacy e Dati",
                         "testo_completo": "t", "data_pubblicazione": "2026-12-01", "ong_collegate": legami})


def test_registro_si_allunga_e_vale_l_ultima(tmp_path):
    p = str(tmp_path / "l.csv")
    assert lr.carica_revisioni(p) == {}
    riga = {"url": "a", "titolo": "A, b", "ong": NOYB, "proposta": "affine"}
    lr.salva_revisioni([{**riga, "stato": "rimosso"}], p)
    lr.salva_revisioni([{**riga, "stato": "confermato"}], p)
    assert lr.carica_revisioni(p) == {("a", NOYB): "confermato"} and len(pd.read_csv(p)) == 2
    with pytest.raises(ValueError):
        lr.salva_revisioni([{**riga, "stato": "boh"}], p)


def test_revisioni_applicate_e_reversibili():
    prendi = lambda rev: {v["ong"]: v["stato"] for v in dati.applica_revisioni(_df(), rev)["ong_collegate"][0]}
    assert prendi({}) == {NOYB: ""}
    assert prendi({("a", NOYB): "rimosso", ("a", HERMES): "confermato"}) == {NOYB: "rimosso", HERMES: "confermato"}
    assert prendi({("a", NOYB): "", ("a", HERMES): "rimosso"}) == {NOYB: ""}


def test_mappa_sceglie_i_piu_rilevanti_e_non_cambia_con_le_revisioni():
    # doppio riscontro (a), poi affine (b); la sola citazione (c) va in tabella
    for rev in ({}, {("a", NOYB): "rimosso"}, {("d", HERMES): "confermato"}):
        mappa, altri = dati.scegli_per_mappa(dati.applica_revisioni(_df(), rev), 2)
        assert mappa["url"].tolist() == ["a", "b"] and altri["url"].tolist() == ["c", "d"]
    mappa, _ = dati.scegli_per_mappa(dati.applica_revisioni(_df(), {}), 1, ong=[EDRI])
    assert mappa["url"].tolist() == ["b"]


def test_azione_tradotta_solo_se_valida():
    df = dati.applica_revisioni(_df(), {})
    assert [(r["ong"], r["stato"], r["proposta"]) for r in
            dati.righe_revisione(df, {"url": "a", "ong": NOYB, "verso": HERMES})] == [
        (NOYB, "rimosso", "nominata e affine"), (HERMES, "confermato", "")]
    for sbagliata in ({"url": "z", "ong": NOYB, "stato": "rimosso"}, {"url": "a", "ong": "Inventata", "stato": "confermato"},
                      {"url": "a", "ong": NOYB, "stato": "boh"}, {}):
        assert dati.righe_revisione(df, sbagliata) == []


def test_tabella_senza_i_rimossi_e_mappa_statica_sicura():
    df = dati.applica_revisioni(_df(), {("c", EDRI): "rimosso", ("d", HERMES): "confermato"})
    df.loc[0, "titolo"] = "</script><b>x"
    blocchi = V.vista_ricerca(df, 2)
    mappa = blocchi[1].blocchi[0]
    tabella = blocchi[2].blocchi[0].df
    assert tabella["ONG"].tolist() == [HERMES] and tabella["Motivo"].tolist() == ["Scelta da noi"]
    html = tema.mappa_statica('ricerca', tema.mappa_ricerca_js(), 'mappaRicerca(radice,dati,null);', mappa.dati,
                              tema.mappa_ricerca_css())
    assert html.count("</script>") == 1
    json.dumps(mappa.dati)
