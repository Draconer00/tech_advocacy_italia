import sys
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from nlp.deduplication import deduplica_dataframe
from scrapers import comune, scraper_dati_aperti as aperti, scraper_ong
from scrapers.scraper_feeds import e_rilevante
from scrapers.scraper_ong import FONTI_ONG, PROFILI_ONG
from utils.archivio import sincronizza

RSS = b"""<rss version="2.0"><channel><title>t</title><item><title>A &amp; B</title>
<link>/uno</link><description>&lt;p&gt;Ciao&lt;/p&gt;</description></item></channel></rss>"""


class Risposta:
    url, headers = "https://esempio.it/feed", {"content-type": "text/xml"}

    def __init__(self, content, errore=False):
        self.content, self.errore = content, errore

    def raise_for_status(self):
        if self.errore:
            raise comune.requests.HTTPError("404")


@pytest.fixture(autouse=True)
def cartella(tmp_path, monkeypatch):
    monkeypatch.setattr(comune, "DATA", tmp_path)
    return tmp_path


def test_un_feed_rotto_non_ferma_gli_altri(cartella, monkeypatch):
    risposte = {"buono": Risposta(RSS), "vuoto": Risposta(b"<html></html>"), "rotto": Risposta(b"no", True)}
    monkeypatch.setattr(comune.requests.Session, "get", lambda self, url, **k: risposte[url])
    monkeypatch.setattr(comune.time, "sleep", lambda s: None)
    feed = comune.scarica_feed({n: n for n in risposte})
    assert [len(v) for v in feed.values()] == [1, 0, 0]
    assert comune.leggi_voce(feed["buono"][0]) == ("A & B", "Ciao")
    assert feed["buono"][0]["link"] == "https://esempio.it/uno"
    assert sorted(p.name.split("_")[0] for p in (cartella / "snapshots").iterdir()) == ["rotto", "vuoto"]


def test_salva_aggiunge_senza_ripetere(cartella):
    a, b = (comune.documento("x", "t", n, n, "u", "", colonna=n) for n in "ab")
    comune.salva([a], "x")
    comune.salva([a, b], "x")
    comune.salva([], "x")
    assert pd.read_csv(cartella / "raw" / "x_sample.csv")["titolo"].tolist() == ["a", "b"]


def test_ogni_ong_ha_un_profilo():
    assert all({"tipo_organizzazione", "area_geografica", "descrizione"} <= PROFILI_ONG[n].keys() for n in FONTI_ONG)


@pytest.mark.parametrize("testo, atteso", [
    ("Spyware contro i giornalisti", True),
    ("Una legge nazionale sull'IA", True),
    ("Consigli ai lettori, garantendo la traduzione simultanea", False),
    ("La roadmap per i dirigenti", False),
])
def test_filtro_italiano(testo, atteso):
    assert e_rilevante(testo, "it") is atteso


def test_consultazione_usa_la_scadenza_aperta_piu_vicina():
    def fase(stato, fine):
        return {"receivingFeedbackStatus": stato, "feedbackStartDate": "2026/12/01 10:00:00", "feedbackEndDate": fine}
    fasi = [fase("CLOSED", "2027/01/01 23:59:59"), fase("OPEN", "2027/01/18 23:59:59"),
            fase("OPEN", "2027/01/15 23:59:59"), fase("OPEN", "2026/12/02 23:59:59"), fase("OPEN", None)]
    assert aperti.scadenza_aperta(fasi, date(2026, 12, 28)) == ("2026-12-01", date(2027, 1, 15))
    assert aperti.scadenza_aperta(fasi[:1], date(2026, 12, 28)) is None


def test_eurlex_preferisce_la_sentenza_alla_sintesi(monkeypatch):
    righe = [{"celex": c, "data": "2026-12-01", "titolo": t} for c, t in [
        ("62025CJ0001_RES", "Sentenza.#A contro B.#Sintesi"), ("62025CJ0001", "Sentenza.#A contro B.#Dati personali"),
        ("62025CJ0002_RES", "Sentenza.#C contro D.#Privacy"), ("52026XX0003", "Bilancio dell'agenzia")]]
    monkeypatch.setattr(aperti, "_sparql", lambda *a: righe)
    doc = aperti.scarica_eurlex()
    assert [d["celex"] for d in doc] == ["62025CJ0001", "62025CJ0002"]
    assert doc[0]["titolo"] == "Sentenza. A contro B." and doc[0]["testo_completo"].endswith("Dati personali")


def test_archivio_non_raggiungibile_non_ferma_la_raccolta(monkeypatch):
    monkeypatch.setattr(aperti, "scarica_json", lambda *a, **k: None)
    assert aperti.scarica_consultazioni() == ([], [])
    assert aperti.scarica_eurlex() == aperti.scarica_senato() == []


def _portale(monkeypatch, pagine: list[list[int]], totale: int):
    def risposta(nome, url, parametri, **k):
        if "groupInitiatives" in url:
            return {"topics": []}
        n = parametri["page"]
        if pagine[n] is None:
            return None
        return {"initiativeResultDtoPage": {"totalElements": totale, "totalPages": len(pagine), "content": [
            {"id": float(i), "shortTitle": f"Fishing rules {i}", "currentStatuses": [
                {"receivingFeedbackStatus": "OPEN", "feedbackStartDate": "2026/12/01 10:00:00",
                 "feedbackEndDate": "2099/01/15 23:59:59"}]} for i in pagine[n]]}}
    monkeypatch.setattr(aperti, "scarica_json", risposta)


def test_le_consultazioni_si_leggono_da_tutte_le_pagine(monkeypatch):
    _portale(monkeypatch, [[1, 2], [3]], 3)
    documenti, verifiche = aperti.scarica_consultazioni()
    assert documenti == []  # fuori tema, ma registrate
    assert [v["scadenza"] for v in verifiche] == ["2099-01-15"] * 3 and verifiche[2]["url"].endswith("/3_it")


def test_un_elenco_incompleto_non_vale_come_verifica(monkeypatch):
    for pagine, totale in (([[1, 2], None], 3), ([[1, 2]], 3), ([[]], 0)):
        _portale(monkeypatch, pagine, totale)
        assert aperti.scarica_consultazioni()[1] == []


@pytest.mark.parametrize("titoli, testo_it, testo_en, argomenti, atteso", [
    ("Digitalisation of asylum case management systems", "", "", ["ASYL"], True),
    ("Servizi postali", "Regole sui dati personali", "", [], True),
    ("Connectivity rules", "", "", ["DIGITAL"], True),
    ("Tutela dei consumatori", "", "enforcement in the digital age", ["CONSUM"], False),
    ("Biocarburanti", "", "", ["ENERGY"], False),
])
def test_consultazione_in_tema(titoli, testo_it, testo_en, argomenti, atteso):
    assert aperti.consultazione_in_tema(titoli, testo_it, testo_en, argomenti) is atteso


@pytest.mark.parametrize("voce, atteso", [
    ({"summary": "Breve", "content": [{"value": "<p>Testo completo</p>"}]}, "<p>Testo completo</p>"),
    ({"summary": "Un sommario lungo", "content": [{"value": "<div><img src='x.png' alt=''></div>"}]}, ""),
    ({"summary": "Solo sommario"}, ""),
    ({}, ""),
])
def test_articolo_completo_solo_se_dice_piu_del_sommario(voce, atteso):
    assert comune.articolo_voce(voce) == atteso


def test_l_articolo_intero_aggiorna_l_archivio_senza_cambiare_il_sommario(monkeypatch, tmp_path):
    voce = {"title": "Titolo", "summary": "Breve", "link": "u"}
    raccolte = iter([[voce], [voce | {"content": [{"value": "Articolo intero"}]}], [voce]])
    monkeypatch.setattr(scraper_ong, "FONTI_ONG", {"Antigone": "x"})
    monkeypatch.setattr(scraper_ong, "scarica_feed", lambda fonti: {"Antigone": next(raccolte)})
    archivio = tmp_path / "archivio"
    archivio.mkdir()
    esiti = []
    for giorno in range(3):  # solo sommario, poi l'articolo, poi di nuovo solo sommario
        raw = tmp_path / str(giorno)
        raw.mkdir()
        pd.DataFrame(scraper_ong.scarica_ong()).to_csv(raw / "ong_sample.csv", index=False)
        esiti.append(sincronizza(raw, archivio)["ong_sample.csv"])
    assert esiti == [(1, 1), (2, 1), (2, 0)]
    righe = pd.read_csv(archivio / "ong_sample.csv", keep_default_na=False)
    assert righe["id_univoco"].nunique() == 1 and righe["testo_completo"].tolist() == ["Titolo Breve"] * 2
    assert deduplica_dataframe(righe)["articolo_completo"].tolist() == ["Articolo intero"]


@pytest.mark.parametrize("risposta, atteso", [
    ([{"link": "u", "content": {"rendered": "<p>Tutto il testo</p>"}}], "<p>Tutto il testo</p>"),
    (None, "Testo troncato"),  # il sito non risponde: resta quello del feed
])
def test_articolo_intero_dal_sito_se_il_feed_lo_tronca(monkeypatch, risposta, atteso):
    voce = {"title": "T", "summary": "Breve", "link": "u", "content": [{"value": "Testo troncato"}]}
    monkeypatch.setattr(scraper_ong, "scarica_feed", lambda fonti: {"Privacy Network": [voce]})
    monkeypatch.setattr(scraper_ong, "scarica_json", lambda *a, **k: risposta)
    assert scraper_ong.scarica_ong()[0]["articolo_completo"] == atteso
