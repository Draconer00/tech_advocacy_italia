import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scrapers import comune
from scrapers.scraper_ong import FONTI_ONG, PROFILI_ONG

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
