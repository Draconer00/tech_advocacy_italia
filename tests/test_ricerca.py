import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path[:0] = [str(Path(__file__).resolve().parent.parent), str(Path(__file__).resolve().parent.parent / "app")]
import dati
from nlp import ricerca
from scrapers import comune, scraper_ricerca as sr


def _voce(i, **extra):
    return {"id": f"W{i}", "doi": None, "title": f"Titolo {i}", "publication_date": "2026-12-01", "language": "en",
            "abstract_inverted_index": {"dati": [1], "I": [0]}, "authorships": [], **extra}


def test_riassunto_ricostruito_in_ordine():
    assert sr.testo_da_indice({"privacy": [1, 3], "La": [0], "è": [2]}) == "La privacy è privacy"
    assert sr.testo_da_indice(None) == ""


def test_raccolta_unisce_ricerche_e_citazioni(monkeypatch):
    chiamate = []

    def finta(nome, url, parametri, intestazioni=None):
        chiamate.append((parametri, intestazioni))
        voci = [_voce(1), _voce(2)] if "fulltext.search:noyb" in parametri["filter"] else [_voce(1)]
        return {"results": voci, "meta": {"count": len(voci)}}

    monkeypatch.setattr(sr, "scarica_json", finta)
    monkeypatch.setattr(sr, "leggi_chiave", lambda n: "segreta")
    monkeypatch.setattr(sr, "CITAZIONI", {"Noyb": "noyb", "EDRi": "EDRi"})
    doc = {d["id_openalex"]: d for d in sr.scarica_ricerca()}
    assert doc["W1"]["ong_citate"] == "EDRi|Noyb" and doc["W2"]["ong_citate"] == "Noyb"
    assert doc["W1"]["testo_completo"] == "I dati"
    # la chiave viaggia solo nell'intestazione, mai nell'indirizzo che può finire nei log
    assert all("segreta" not in str(p) and i == {"Authorization": "Bearer segreta"} for p, i in chiamate)


def test_chiave_da_ambiente_o_env(tmp_path, monkeypatch):
    monkeypatch.setattr(comune, "DATA", tmp_path / "data")
    monkeypatch.delenv("PROVA_KEY", raising=False)
    assert comune.leggi_chiave("PROVA_KEY") == ""
    (tmp_path / ".env").write_text("ALTRA=x\nPROVA_KEY=abc\n", encoding="utf-8")
    assert comune.leggi_chiave("PROVA_KEY") == "abc"
    monkeypatch.setenv("PROVA_KEY", "ambiente")
    assert comune.leggi_chiave("PROVA_KEY") == "ambiente"


def test_collegamento_richiede_tema_comune_e_somiglianza():
    articoli = pd.DataFrame({"temi_rilevati": ["Sorveglianza|Diritti Digitali", "Minori|Diritti Digitali"],
                             "ong_citate": ["", "EDRi"]})
    ong = pd.DataFrame({"nome_organizzazione": ["noyb", "noyb", "EFF"], "titolo": ["a", "b", "c"], "url": ["u"] * 3,
                        "temi_rilevati": ["Sorveglianza", "Sorveglianza", "Diritti Digitali"]})
    primo, secondo = ricerca.collega(articoli, ong, np.array([[.7, .8, .9], [.9, .9, .9]]))
    assert [(c["ong"], c["titolo"], c["tema"]) for c in primo] == [("noyb", "b", "Sorveglianza")]
    assert secondo == [{"ong": "EDRi", "motivo": "cita"}]
    assert ricerca.collega(articoli[:1], ong, np.full((1, 3), .6)) == [[]]


def test_versioni_unite_senza_perdere_citazioni():
    df = pd.DataFrame({"url": ["u", "u", "v"], "ong_citate": ["noyb", "", ""], "titolo": ["vecchio", "nuovo", "z"],
                       "data_scraping": ["2026-12-01", "2026-12-02", "2026-12-01"]})
    r = ricerca.unisci_versioni(df).set_index("url")
    assert r.loc["u", ["titolo", "ong_citate"]].tolist() == ["nuovo", "noyb"] and len(r) == 2


def test_filtri_ricerca():
    df = pd.DataFrame({"titolo": ["A", "B", "C"], "testo_completo": ["spyware", "", ""], "temi": ["Minori", "Minori", "X"],
                       "ong_collegate": [[{"ong": "noyb"}], [], [{"ong": "EFF"}]]})
    prendi = lambda **k: dati.filtra_ricerca(df, **k)["titolo"].tolist()
    assert prendi() == ["A", "C"]
    assert prendi(solo_collegati=False, temi=["Minori"]) == ["A", "B"]
    assert prendi(ong=["EFF"]) == ["C"] and prendi(testo="SPYWARE") == ["A"]
