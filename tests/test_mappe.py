import sys
from pathlib import Path

import networkx as nx
import pandas as pd
import pytest

RADICE = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RADICE), str(RADICE / "app")]
import dati
import grafici
import tema
from nlp.posizionamento import misura, pulisci


def _rete():
    g = nx.Graph()
    for i in range(12):
        g.add_node(f"ong{i}", label=f"Organizzazione {i}", group="ONG")
    for i in range(18):
        g.add_node(f"tema{i}", label=f"Tema di prova {i}", group="Tema")
        g.add_edge(f"ong{i % 12}", f"tema{i}")
    g.add_edge("ong0", "ong1")
    for i in range(30):
        g.add_node(f"notizia:{i}", label=f"Notizia {i}", titolo=f"Notizia {i}", group="Notizia",
                   url="https://x", data="2026-12-01", fonte="Fonte", testo="")
        g.add_edge(f"ong{i % 3}", f"notizia:{i}")
    return g


def test_rete_stessi_dati_stessa_mappa():
    assert grafici.mappa_rete(_rete()) == grafici.mappa_rete(_rete())


def test_rete_i_nomi_non_si_coprono_su_nessuno_schermo():
    m = grafici.mappa_rete(_rete())
    fissi = [n for n in m["nodi"] if n["padre"] is None]
    assert len(fissi) == 30 and len(m["riquadri"]) == 3
    for q, (larga, alta) in enumerate(m["riquadri"]):
        *_, ong, tema_ = grafici._RIQUADRI[q]
        box = []
        for n in fissi:
            (carattere, h), bordo = (ong, 4) if n["gruppo"] == "ONG" else (tema_, 11)
            x, y = n["posti"][q]
            box.append((x, y + (h / 2 if n["gruppo"] == "ONG" else 0), len(n["nome"]) * carattere + bordo, h))
        for i, (x, y, w, h) in enumerate(box):
            assert w - .2 <= x <= larga - w + .2 and h - .2 <= y <= alta - h + .2
            for x2, y2, w2, h2 in box[:i]:
                assert abs(x - x2) > w + w2 - .3 or abs(y - y2) > h + h2 - .3


def test_rete_ogni_notizia_sta_accanto_a_chi_la_pubblica():
    nodi = grafici.mappa_rete(_rete())["nodi"]
    notizie = [n for n in nodi if n["padre"] is not None]
    assert len(notizie) == 30
    assert {nodi[n["padre"]]["gruppo"] for n in notizie} == {"ONG"}


def _documenti(righe):
    """(fonte, giorni fa, temi, quanti) -> documenti nel formato della vista unificata."""
    oggi = pd.Timestamp.now()
    return pd.DataFrame([
        {"url": f"https://x/{i}-{j}", "titolo": f"T{i}-{j}", "fonte": fonte, "sottofonte": "", "temi": temi,
         "data": (oggi - pd.Timedelta(days=giorni)).date(), "livello_allarme": 1}
        for i, (fonte, giorni, temi, quanti) in enumerate(righe) for j in range(quanti)])


def test_rete_un_legame_con_un_tema_va_misurato_sui_documenti():
    ong = _documenti([
        ("AlgorithmWatch", 60, "Intelligenza Artificiale|Diritti Digitali", 20),
        ("AlgorithmWatch", 60, "Lavoro", 2),        # 2 su 23: meno di uno su dieci
        ("AlgorithmWatch", 60, "Minori", 1),        # un solo documento
        ("Access Now", 400, "Sorveglianza", 9),     # troppo vecchi
        ("AI Act Monitor", 5, "Intelligenza Artificiale", 3),  # non è un'ONG
    ])
    G = dati.costruisci_grafo(ong, ong, {})
    assert set(G["AlgorithmWatch"]) == {"Intelligenza Artificiale"}
    assert "Intelligenza Artificiale 20" in G.nodes["AlgorithmWatch"]["testo"]
    assert "Access Now" in G.graph["fuori"] and "Access Now" not in G
    assert "AI Act Monitor" not in G and "AI Act Monitor" not in G.graph["fuori"]
    s = dati.statistiche_grafo(G)
    assert (s["ONG"], s["Tema"], s["archi"], s["Notizia"], s["NotiziaGenerale"]) == (1, 1, 1, 0, 3)


def test_rete_le_notizie_seguono_i_temi_del_radar():
    altre = _documenti([
        ("Garante Privacy", 3, "Decisioni Istituzionali|Privacy e Dati|Diritti Digitali", 1),
        ("Tech News", 3, "Diritti Digitali", 1),    # solo il tema ampio: nessun posto
        ("Tech News", 90, "Cybersicurezza", 1),     # fuori dalla finestra
    ])
    ong = _documenti([("Access Now", 3, "Sorveglianza", 1)]).assign(url="https://x/ong", titolo="Dell'ONG")
    G = dati.costruisci_grafo(ong, pd.concat([altre, ong]), {})
    assert [n for n in G if G.nodes[n]["group"] == "NotiziaGenerale"] == ["notizia:https://x/0-0"]
    mappa = grafici.mappa_rete(G)
    nodi, archi = mappa["nodi"], mappa["archi"]
    notizie = {n["nome"]: (i, n) for i, n in enumerate(nodi) if n["padre"] is not None}
    i, n = notizie["T0-0"]
    assert nodi[n["padre"]]["nome"] == "Privacy e Dati"   # l'argomento prima dell'aspetto trasversale
    assert {nodi[a]["nome"] for a, b in archi if b == i} == {"Privacy e Dati", "Decisioni Istituzionali"}
    i, n = notizie["Dell'ONG"]
    assert nodi[n["padre"]]["nome"] == "Access Now"       # accanto a chi la pubblica
    assert {nodi[a]["nome"] for a, b in archi if b == i} == {"Access Now", "Sorveglianza"}


def _articoli_ong(ong, testi, giorni_fa=10):
    data = (pd.Timestamp.now("UTC") - pd.Timedelta(days=giorni_fa)).strftime("%Y-%m-%d")
    return pd.DataFrame({"titolo": [f"Titolo {i}" for i in range(len(testi))], "testo_completo": testi,
                         "nome_organizzazione": ong, "data_pubblicazione": data, "url": "https://x"})


def test_posizione_misurata_solo_sugli_articoli_con_margine_e_soglia():
    df = pd.concat([
        _articoli_ong("Antigone", ["Il tribunale in Italia"] * 4 + ["Il software in Europa"]),
        _articoli_ong("EDRi (Europa)", ["The court in Brussels"] * 4 + ["Nothing to measure"]),   # 4 utili: pochi
        _articoli_ong("Access Now", ["The court in Brussels"] * 5, giorni_fa=400),                # troppo vecchi
        _articoli_ong("Commissione Europea DG Connect", ["The law in Europe"] * 9)])              # non è una ONG
    articoli, ong = dati.prepara_posizionamento(df)
    r = ong.set_index("nome")
    assert set(r.index) == set(dati.ONG_COLLEGABILI)
    assert r.index[r["in_mappa"]].tolist() == ["Antigone"]
    assert r.loc["Antigone", "mondo"] == pytest.approx(-.8) and r.loc["Antigone", "legale"] == pytest.approx(.3)
    assert r.loc["Antigone", "margine_mondo"] == pytest.approx(2.776 * .4472 / 5 ** .5, abs=1e-3)
    assert r.loc["EDRi (Europa)", ["articoli", "n_mondo", "n_legale"]].tolist() == [5, 4, 4]
    assert r.loc["Access Now", "articoli"] == 0

    m = grafici.mappa_posizionamento(articoli, ong)
    assert [n["nome"] for n in m["nodi"] if n["gruppo"] == "ONG"] == ["Antigone"]
    assert (m["nodi"][0]["x"], m["nodi"][0]["y"]) == (-.8, -.3)   # sullo schermo "legale" sta in alto
    assert len(m["archi"]) == 5


def test_gli_articoli_di_una_ong_sono_dal_piu_recente():
    oggi = pd.Timestamp.now("UTC")
    date = [(oggi - pd.Timedelta(days=g)).strftime(f) for g, f in
            ((40, "%a, %d %b %Y %H:%M:%S +0000"), (5, "%Y-%m-%d"), (90, "%a, %d %b %Y %H:%M:%S +0000"))]
    df = _articoli_ong("Antigone", ["Il tribunale in Italia"] * 3).assign(data_pubblicazione=date)
    assert dati.prepara_posizionamento(df)[0]["titolo"].tolist() == ["Titolo 1", "Titolo 0", "Titolo 2"]


def test_l_area_corretta_a_mano_prevale_sui_luoghi_citati():
    df = _articoli_ong("Antigone", ["Il tribunale in Italia"] * 5).assign(area_corretta=["Asia"] + [None] * 4)
    assert dati.prepara_posizionamento(df)[1].set_index("nome").loc["Antigone", "mondo"] == pytest.approx(-.6)


@pytest.mark.parametrize("testo, mondo, legale", [
    ("Rapid scraping of undefined things", None, -.5),          # non "api" in rapid né "fine" in undefined
    ("La causa", None, None),                                   # senza luoghi né parole non c'è un valore
    ("A court in the United States, a law in Italy", 0, 2 / 3),
    ("La Camera dei deputati e le telecamere", None, 0),        # "camera" da sola non è tecnica
    ("Das KI-Migrationsverwaltungsgesetz", None, .5),
])
def test_misura_di_un_articolo(testo, mondo, legale):
    m = misura(testo)
    assert m["mondo"] == (None if mondo is None else pytest.approx(mondo))
    assert m["legale"] == (None if legale is None else pytest.approx(legale))


def test_la_firma_del_feed_non_conta_come_luogo():
    testo = "A hearing. The post A hearing appeared first on European Digital Rights (EDRi) ."
    assert misura(pulisci(testo, "EDRi (Europa)"))["mondo"] is None
    assert misura(pulisci("Un convegno di The Good Lobby Italia", "The Good Lobby Italia"))["mondo"] is None


def test_un_titolo_non_puo_chiudere_lo_script_dell_export():
    html = tema.mappa_statica("prova", "", "mappaRadar", {"nodi": [{"nome": "</script><b>x"}]}, "")
    assert "</script><b>" not in html


def test_ogni_sezione_del_menu_ha_la_sua_pagina():
    sorgente = (RADICE / "app" / "dashboard.py").read_text(encoding="utf-8")
    for sid, *_ in tema.SEZIONI:
        assert f"def pagina_{sid}(" in sorgente
