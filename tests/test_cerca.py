import sys
from pathlib import Path

import pandas as pd
import pytest

RADICE = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RADICE), str(RADICE / "app")]
import cerca
import tema
import viste

GRUPPI = [["riconoscimento facciale", "facial recognition"], ["AI Act", "Artificial Intelligence Act"],
          ["intelligenza artificiale", "AI", "IA"], ["sanzione", "multa"]]


def trova(domanda, *documenti, gruppi=GRUPPI):
    """Titoli trovati, nell'ordine in cui compaiono."""
    df = pd.DataFrame([{"titolo": d[0], "testo": d[1], "data": d[2] if len(d) > 2 else None} for d in documenti])
    return cerca.cerca(cerca.prepara(df), cerca.analizza(domanda, gruppi))


@pytest.mark.parametrize("domanda, testo, atteso", [
    ("sanzioni", "Una sanzione a Meta", True),
    ("sanzion", "Le sanzioni", True),
    ("garante", "Il GARANTE decide", True),
    ("garante", "per garantire i diritti", False),
    ("usa", "la causa è chiusa", False),
    ("meta", "ha i metadati", False),
    ("verifica dell’età", "la verifica dell'eta degli utenti", True),
    ("riconoscimento facciale", "Facial recognition in schools", True),
    ("riconoscimento facciale", "facial-recognition ban", True),
    ('"riconoscimento facciale"', "Facial recognition in schools", False),
    ("“libertà di stampa”", "la libertà di stampa", True),
    ('"libertà di stampa"', "libertà e stampa", False),
    ("ai", "L’AI nelle scuole", True),
    ("ai", "rivolto ai cittadini", False),
    ("garante scuola", "Il Garante e il lavoro", False),
    ("garante scuola", "Il Garante scrive alle scuole", True),
    ("sanzioni ai dirigenti", "multa per i dirigenti", True),
    ("ai act", "the AI Act applies", True),
    ("c++", "scritto in C++ e Python", True),
    ("(", "una (parentesi)", False),
])
def test_cosa_trova(domanda, testo, atteso):
    assert (len(trova(domanda, ("Titolo", testo))) == 1) is atteso


def test_senza_parole_non_trova_nulla():
    for domanda in ("", "   ", '"', "?"):
        assert trova(domanda, ("Titolo", "testo")).empty


def test_equivalenti_visibili_e_rimovibili():
    concetti = cerca.analizza("Riconoscimento facciale scuola", GRUPPI)
    assert [(c.testo, c.equivalenti) for c in concetti] == [
        ("Riconoscimento facciale", ("facial recognition",)), ("scuola", ())]
    concetti = cerca.senza_equivalenti(concetti[:1], ["facial recognition"])
    indice = cerca.prepara(pd.DataFrame([{"titolo": "Facial recognition", "testo": "", "data": None}]))
    assert cerca.cerca(indice, concetti).empty


def test_prima_il_titolo_poi_la_data():
    r = trova("spyware", ("Vecchio spyware", "", "2024-01-01"), ("A", "uno spyware", "2026-12-01"),
              ("Senza data", "spyware"), ("Nuovo spyware", "", "2026-01-01"))
    assert list(r["titolo"]) == ["Nuovo spyware", "Vecchio spyware", "A", "Senza data"]


def test_estratto_mostra_la_parola_e_non_ripete_il_titolo():
    r = trova("spyware", ("Il caso", "Il caso. " + "parola " * 200 + "usato uno Spyware contro " + "altro " * 200)).iloc[0]
    assert "<mark>Spyware</mark>" in r["estratto_html"]
    assert r["estratto_html"].startswith("…") and r["estratto_html"].endswith("…")
    assert len(r["estratto_html"]) < 320
    assert trova("caso", ("Il caso", "Il caso Seguono i fatti")).iloc[0]["estratto_html"] == "Seguono i fatti"


def test_il_testo_delle_fonti_resta_innocuo():
    r = trova("script", ("<script>alert(1)</script>", "<img src=x onerror=alert(1)> script")).iloc[0]
    scheda = tema.doc_card(r.to_dict())
    assert "<script>" not in scheda and "<img" not in scheda
    assert "&lt;<mark>script</mark>&gt;" in scheda


def test_normalizzare_conserva_le_posizioni():
    testo = "İstanbul ß ﬁne È «città» L’età…"
    assert len(cerca.normalizza(testo)) == len(testo)


def test_elenco_degli_equivalenti():
    gruppi = cerca.carica_equivalenti()
    assert gruppi and all(len(g) > 1 for g in gruppi)
    termini = [cerca.normalizza(t) for g in gruppi for t in g]
    assert len(termini) == len(set(termini)), "un termine sta in un solo gruppo"


def test_vista_senza_risultati_e_con_scarti():
    vuota = trova("zzz", ("Titolo", "testo"))
    scarti = cerca.prepara(pd.DataFrame([{"titolo": "zzz", "fonte": "F", "data": None, "motivo_scarto": "M", "url": "u"}]))
    blocchi = viste.vista_cerca(vuota, 20, cerca.cerca(scarti, cerca.analizza("zzz", [])))
    assert "Nessuna notizia trovata" in blocchi[0].html
    assert blocchi[1].titolo == "Tra i documenti scartati (1)"
    assert "Togliendo i filtri ne trovi 3" in viste.vista_cerca(vuota, 20, vuota, senza_filtri=3)[0].html


def test_si_cerca_anche_nell_articolo_intero():
    indice = cerca.prepara(pd.DataFrame([{"titolo": "Un titolo", "testo": "Breve", "data": None, "url": "u",
                                          "articolo": "In fondo si parla di biometria"}]))
    assert len(cerca.cerca(indice, cerca.analizza("biometria", []))) == 1
