import sys
from pathlib import Path

import networkx as nx
import pandas as pd

RADICE = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RADICE), str(RADICE / "app")]
import grafici
import tema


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


def test_posizionamento_esclude_le_ong_senza_articoli():
    ong = pd.DataFrame({"nome": ["Con", "Senza"], "score_geografia": [.5, 0], "score_tech_legale": [.2, 0],
                        "numero_articoli": [1, 0]})
    notizie = pd.DataFrame({"titolo": ["T"], "nome_organizzazione": ["Con"], "score_geografia": [.4],
                            "score_tech_legale": [.1], "data_pubblicazione": ["2026-12-01"], "url": ["https://x"]})
    m = grafici.mappa_posizionamento(notizie, ong)
    assert [n["nome"] for n in m["nodi"]] == ["Con", "T"]
    assert m["archi"] == [(0, 1)]


def test_un_titolo_non_puo_chiudere_lo_script_dell_export():
    html = tema.mappa_statica("prova", "", "mappaRadar", {"nodi": [{"nome": "</script><b>x"}]}, "")
    assert "</script><b>" not in html


def test_ogni_sezione_del_menu_ha_la_sua_pagina():
    sorgente = (RADICE / "app" / "dashboard.py").read_text(encoding="utf-8")
    for sid, *_ in tema.SEZIONI:
        assert f"def pagina_{sid}(" in sorgente
