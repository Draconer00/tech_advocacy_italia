"""Sito pubblico: cosa può uscire e cosa no."""
import re
import sys
from pathlib import Path

import pandas as pd
import pytest

RADICE = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RADICE / "app"), str(RADICE)]

import dati
import export_html as E
import viste

LUNGO = "Parola " * 200 + "FINE-TESTO"
SCARTI = pd.DataFrame([{"data_pubblicazione": None, "fonte": "Testata esclusa", "titolo": "Titolo scartato", "motivo_scarto": "Fonte esclusa"}])


@pytest.fixture
def pagina(monkeypatch):
    """Pagina pubblica con schede finte: conta l'involucro, non i dati del PC."""
    def schede(stamp, pubblico):
        assert pubblico
        nomi = [s[0] for s in E.SEZIONI] + ["privacy"]
        return ({n: [viste.Html(f"<p>contenuto-{n}</p>")] for n in nomi},
                pd.DataFrame({"data": [None], "livello_allarme": [2], "fonte": ["X"]}))
    monkeypatch.setattr(E, "costruisci_schede", schede)
    return E.genera_pagina(pubblico=True)


def test_il_sito_non_contatta_altri_servizi(pagina):
    caricati = re.findall(r'(?:src|href)=["\']?(https?:[^"\' >]+)[^>]*(?:rel="stylesheet")?', pagina.split("</head>")[0])
    assert caricati == [] and "googleapis" not in pagina and "cdn.plot" not in pagina
    assert "default-src 'none'" in pagina and "connect-src" not in pagina


def test_segnali_e_topic_restano_fuori(pagina):
    assert "contenuto-segnali" not in pagina and "contenuto-topic" not in pagina
    assert 'href="#segnali"' not in pagina and 'href="#topic"' not in pagina
    assert "contenuto-ong" in pagina


def test_la_nota_sulla_privacy_si_raggiunge_dal_fondo_pagina(pagina):
    assert 'href="#privacy"' in pagina and 'id="tab-privacy"' in pagina


def test_senza_documenti_il_sito_non_viene_riscritto(monkeypatch, tmp_path):
    monkeypatch.setattr(E, "costruisci_schede", lambda *_: ({}, pd.DataFrame()))
    with pytest.raises(SystemExit):
        E.scrivi_sito(str(tmp_path / "sito"))
    assert not (tmp_path / "sito").exists()


def test_l_estratto_pubblico_e_breve():
    df = pd.DataFrame([{"data": None, "categoria": "ONG", "fonte": "Ada", "tipo": "", "titolo": "T", "titolo_originale": "", "url": "https://es.test",
                        "testo": LUNGO, "temi": "", "ambito": "", "livello_allarme": 2, "allarme_motivo": "", "fatto": "", "ordine_fatto": 0, "canale": "ong"}])
    html = E.Renderer()(viste.vista_ong(df, 1, estratto=E.ESTRATTO_PUBBLICO))
    assert "Parola" in html and "FINE-TESTO" not in html
    assert max(len(t) for t in re.findall(r">([^<]*Parola[^<]*)<", html)) <= E.ESTRATTO_PUBBLICO + 5


def test_metodo_pubblico_conta_gli_scarti_senza_elencarli():
    df = pd.DataFrame({"temi": ["x"], "data": [None]})
    html = E.Renderer()(viste.vista_metodo(df, "s", True, SCARTI, pubblico=True))
    assert "fonte esclusa (1)" in html and "Titolo scartato" not in html and "Segnali" not in html
    assert "Titolo scartato" in E.Renderer()(viste.vista_metodo(df, "s", True, SCARTI))


def test_la_pubblicazione_e_spenta_finche_non_la_si_accende():
    testo = (RADICE / ".github" / "workflows" / "update_data.yml").read_text(encoding="utf-8")
    assert "if: vars.SITO_PUBBLICO == 'si'" in testo
    assert testo.count("if: env.SITO_PUBBLICO == 'si'") == 2
