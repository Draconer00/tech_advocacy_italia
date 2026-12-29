import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from nlp.deduplication import deduplica_dataframe
from nlp.theme_matching import carica_temi, rileva_temi_batch, temi_lessicali, testo_principale as principale
from nlp.text_analysis import assegna_geografia, classifica_geografia, estrai_acronimi
from scrapers.scraper_gpdp import estrai_data_pubblicazione


@pytest.mark.parametrize("titolo, testo, attesa", [
    ("Telemarketing", "NEWSLETTER N. 551 dell'11 settembre 2026 Privacy", "2026-09-11"),
    ("Telemarketing", "NEWSLETTER N. 558 del 10 dicembre 2026 Attenti", "2026-12-10"),
    ("Metadati", "Dall'8 gennaio 2027 i datori... Roma, 22 dicembre 2026", "2026-12-22"),
    ("Provvedimento del 17 aprile 2026", "rimosso", "2026-04-17"),
    ("FAQ", "Visto il provvedimento del 6 giugno 2024", ""),  # data citata, non di pubblicazione
    ("FAQ", "Roma, 31 febbraio 2026", ""),
])
def test_data_garante(titolo, testo, attesa):
    assert estrai_data_pubblicazione(titolo, testo) == attesa


@pytest.mark.parametrize("testo, riserva, attesa", [
    ("Elezioni Usa, cosa cambia", "Italia", "USA / Internazionale"),
    ("La usa il 43% degli studenti: è una causa persa", "Italia", "Italia"),
    ("La causa è chiusa, un indiano", "Italia", "Asia"),
    ("La causa è chiusa, accusato il gestore", "Italia", "Italia"),
    ("Tell us what you think", "Europa", "Europa"),
    ("The US Congress and US courts, unlike the EU", "Europa", "USA / Internazionale"),
    ("L'Italia recepisce la direttiva europea", "Italia", "Italia"),
])
def test_geografia_testo(testo, riserva, attesa):
    assert classifica_geografia(testo, riserva) == attesa


def test_geografia_istituzioni():
    df = pd.DataFrame({"testo_completo": ["Stati Uniti", "x"]})
    assert assegna_geografia(df, "Italia").tolist() == ["Italia", "Italia"]
    df["serie"] = ["Unione Europea", "Corte Costituzionale"]
    assert assegna_geografia(df, None).tolist() == ["Europa", "Italia"]


def test_acronimi():
    assert estrai_acronimi("Un tecnico amico, necessari i dati") == []
    assert [a.split(" || ")[0] for a in estrai_acronimi("Multa ICO, AI Act ed eIDAS")] == ["AI ACT", "EIDAS", "ICO"]


def test_deduplica():
    df = pd.DataFrame(
        [("u1", "a", "Determina 1", ""), ("u2", "b", "Determina 2", ""),  # atti simili ma distinti
         ("u3", "c", "Ciao", "Salut"), ("u3", "d", "Salut", "Salut"),  # vince la tradotta
         ("u4", "e", "v1", ""), ("u4", "f", "v2", ""),  # vince l'ultima
         (None, "g", "x", ""), (None, "h", "y", "")],
        columns=["url", "hash_contenuto", "titolo", "titolo_originale"])
    assert deduplica_dataframe(df)["hash_contenuto"].tolist() == ["a", "b", "c", "f", "g", "h"]


def test_sigle_a_parola_intera():
    temi = {"IA": ["AI", "IA", "algoritm"], "Piattaforme": ["DSA"]}
    assert temi_lessicali("La Cina verso una legge sull'IA", temi) == {"IA": "IA"}
    assert temi_lessicali("Consigli ai genitori, handsaw", temi) == {}
    assert temi_lessicali("Gli Algoritmi e il DSA", temi) == {"IA": "algoritm", "Piattaforme": "DSA"}


class _ModelloFinto:
    def encode(self, frasi, **_):  # nessuna vicinanza semantica: conta solo il lessico
        return [[0.0, 0.0]] * len(frasi)


def test_diritti_digitali_e_il_tema_ampio():
    temi = {"Minori": ["minori online"], "Diritti Digitali": ["censura"]}
    minori, censura, niente = rileva_temi_batch(["Tutela dei minori online", "Un caso di censura", "Pesca"],
                                                temi, _ModelloFinto(), gerarchia={})
    assert [(m["tema"], m["metodo"]) for m in minori] == [("Minori", "esatto"), ("Diritti Digitali", "tema_ampio")]
    assert [(m["tema"], m["metodo"]) for m in censura] == [("Diritti Digitali", "esatto")]
    assert niente == []


def test_temi_specifici_solo_da_titolo_e_inizio():
    temi = {"Privacy": ["privacy"], "Minori": ["minori online"], "Diritti Digitali": ["censura"]}
    casi = [("Un convegno del Garante Privacy", "Auguri a tutti"),          # nome di ente
            ("Bilancio", "x " * 300 + "minori online"),                    # citazione in fondo
            ("Determina 1/26", "Questo contenuto contiene dati personali"),
            ("Smart toys", "NEWSLETTER N. 558 minori online"),             # testo di altre notizie
            ("Più privacy per tutti", "")]
    esiti = rileva_temi_batch([x for _, x in casi], {**temi, "Dati": ["dati personali"]}, _ModelloFinto(),
                              gerarchia={}, titoli=[t for t, _ in casi])
    assert [[m["tema"] for m in e] for e in esiti] == [
        [], ["Diritti Digitali"], [], ["Diritti Digitali"], ["Privacy", "Diritti Digitali"]]


def test_temi_trasversali_non_rendono_pertinente():
    temi = {"Privacy e Dati": ["gdpr"], "Diritti Digitali": ["censura"],
            "Decisioni Istituzionali": ["fined"], "Lavoro": ["lavorator"]}
    esiti = rileva_temi_batch(["Company fined for GDPR breach", "Company fined for pollution",
                               "Undefined GDPR rules", "Lavoratori in piazza. " + "x " * 300 + "censura"],
                              temi, _ModelloFinto(), gerarchia={})
    assert [[m["tema"] for m in e] for e in esiti] == [
        ["Privacy e Dati", "Diritti Digitali", "Decisioni Istituzionali"], [],
        ["Privacy e Dati", "Diritti Digitali"], ["Diritti Digitali", "Lavoro"]]


def test_proposte_di_legge_tra_le_decisioni():
    temi = {"Decisioni Istituzionali": carica_temi()["Decisioni Istituzionali"]}
    for testo in ("Disegno di legge C.3130", "Il Parlamento adotta la proposta di direttiva", "The CNIL fined Criteo"):
        assert temi_lessicali(testo, temi), testo
    assert temi_lessicali("Undefined rules, a billion users", temi) == {}


def test_privacy_da_sola_conta_solo_nel_titolo():
    temi = carica_temi()
    trova = lambda titolo, testo: "Privacy e Dati" in temi_lessicali(principale(titolo, testo), temi)
    assert trova("Apple inciampa sulla privacy", "")
    assert not trova("Bar e clienti", "Una questione di privacy per tutti")
    assert trova("Bar e clienti", "Reclamo per violazione del GDPR")
    assert "Cybersicurezza" in temi_lessicali("Violazione dei dati: multa a X", temi)
