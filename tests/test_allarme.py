import sys
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

sys.path[:0] = [str(Path(__file__).resolve().parent.parent), str(Path(__file__).resolve().parent.parent / "app")]
import dati
from utils.feedback_schema import append_correzioni
from nlp.allarme import importo_sanzione, valuta_urgenza
from nlp.rilevanza import motivo_scarto
from nlp.theme_matching import ha_tema_specifico


@pytest.mark.parametrize("titolo, testo, ong, livello", [
    ("The Irish DPC fines Google 403 000 000 EUR", "", False, 4),
    ("Telemarketing: sanzione di 30mila euro", "", False, 3),  # ogni sanzione è rilevante
    ("Company fined €750,000 for cookies", "", True, 3),  # piccola: non si somma al punto dell'ONG
    ("CNIL fines Google € 50 Mio", "", True, 4),
    ("Il Garante sanziona ASIS Trento", "", False, 3),
    ("AI, fine del lavoro", "", False, 2),
    ("GDPR, cambia la logica delle sanzioni", "", False, 2),
    ("Un caso qualunque", "", False, 2),
    ("Un caso qualunque", "", True, 3),
    ("EU must act now", "", False, 2),  # "act" verbo, non legge
    ("The EU Must Act Now", "", False, 2),
    ("Guide to the Digital Services Act", "", False, 2),  # legge già in vigore
    ("The Digital Fairness Act", "", False, 3),
    ("The SECURE Data Act", "", False, 3),
    ("Commission designates X under the Digital Services Act", "", False, 3),
    ("Il Garante avvia un'istruttoria su X", "", False, 3),
    ("Disegno di legge C.1: Dati", ". Iniziativa: Dep. X. Stato: assegnato (no esame)", False, 1),
    ("Disegno di legge C.1: Dati", ". Iniziativa: Dep. X. Stato: esame in comm.", False, 3),
    ("Rilevato sfruttamento attivo in rete della CVE-1", "", False, 4),
    ("Disponibile PoC per lo sfruttamento della CVE-1", "", False, 2),
    ("Campagna di phishing a tema INPS", "", False, 3),
    ("Tech Monopolies | EFFector 38.21", "", True, 2),
    ("The KIDS Act and facial recognition of refugees", "", True, 5),  # il massimo resta 5
    ("AI platform illegally surveils workers", "", True, 4),
    ("Report on atrocity crimes online", "", True, 4),
    ("Open Source Policy Summit 2027", "", True, 2),
    ("Smart toys", "NEWSLETTER N. 558 sorveglianza di massa", False, 2),  # parla di altre notizie
    ("Titolo", "x" * 500 + " spyware", False, 2),  # solo l'inizio del testo
    # Tipo di notizia: la conclusione vale più del passaggio intermedio.
    ("Court strikes down data retention law", "", False, 3),
    ("noyb files class action against X", "", False, 1),
    ("CJEU: Meta loses noyb complaint", "", False, 3),  # la decisione annulla il passaggio
    ("New report on online tracking", "", False, 3),
    ("NGOs urge the EU to act", "", False, 3),
    ("Call for tenders: Study on marketplaces", "", False, 2),
    ("Why your phone knows you", "", True, 2),
    ("L'algoritmo decide per noi?", "", False, 1),
])
def test_urgenza(titolo, testo, ong, livello):
    assert valuta_urgenza(titolo, testo, ong)[0] == livello


def test_urgenza_spiega_il_punteggio_e_usa_la_scadenza():
    oggi = date(2026, 12, 28)
    assert valuta_urgenza("Consultazione", "", scadenza="2027-01-15", oggi=oggi) == (4, "Scade il 15/01/2027 (+2)")
    assert valuta_urgenza("Consultazione", "", scadenza="2027-05-15", oggi=oggi)[0] == 3
    assert valuta_urgenza("Consultazione", "", scadenza="2026-12-01", oggi=oggi)[0] == 2


@pytest.mark.parametrize("testo, importo", [
    ("fines Xandr € 8.5 Million", 8.5e6), ("fined €550 million", 550e6), ("multa EUR 1 404 000", 1404000),
    ("Sanzione di 70.000 euro", 70000), ("multata per 1,7 milioni di euro", 1.7e6), ("sanzione di 8mila euro", 8000),
    ("Sanzione al ministero", 0), ("CNIL fines Google € 50 Mio", 50e6), ("Criteo's €40M GDPR fine", 40e6),
    ("Messaggio di fine anno", None), ("Deemed illegal, however no fine issued", None), ("Investe 10 milioni di euro", None),
])
def test_importo_sanzione(testo, importo):
    assert importo_sanzione(testo) == importo


@pytest.mark.parametrize("titolo, temi, testata, motivo", [
    ("Buone Feste dal Garante Privacy", "Privacy e Dati", "", "Auguri o promozione"),
    ("Determinazione Co.re.com. Piemonte n. 6/26", "Privacy e Dati", "", "Atto formale"),
    ("Una notizia", "Privacy e Dati", "StartupItalia", "Fonte esclusa"),
    ("Regolamento sulla pesca", "", "", "Fuori dai temi del radar"),
    ("Sanzione a Meta", "Privacy e Dati", "", ""),
    ("The Spanish DPA fined Securitas 100 000 EUR", "", "", ""),  # sanzione di un'autorità privacy
])
def test_motivo_scarto(titolo, temi, testata, motivo):
    assert motivo_scarto(titolo, temi, testata) == motivo


@pytest.mark.parametrize("temi, atteso", [
    ("Diritti Digitali", False), ("Diritti Digitali|Lavoro", False), ("", False), ("Diritti Digitali|Minori", True)])
def test_bonus_ong_solo_su_un_tema_specifico(temi, atteso):
    assert ha_tema_specifico(temi) is atteso


def test_scarti_nascosti_ma_consultabili(tmp_path, monkeypatch):
    monkeypatch.setattr(dati, "CARTELLA_PROCESSED", str(tmp_path))
    monkeypatch.setattr(dati, "PERCORSO_ETICHETTE", str(tmp_path / "etichette.csv"))
    pd.DataFrame({"url": ["a", "b", "c", "d"], "titolo": list("ABCD"), "data_pubblicazione": "2026-12-01",
                  "motivo_scarto": ["", "Atto formale", "", "Atto formale"]}).to_csv(tmp_path / "agcom_analyzed.csv")
    pd.DataFrame({"url": ["c", "d"], "urgenza": [1, 3], "temi": ["NESSUNO", "Minori"]}).to_csv(tmp_path / "etichette.csv")
    assert dati.carica_dati_agcom()["url"].tolist() == ["a", "d"]  # il giudizio a mano prevale
    assert dict(zip(dati.carica_scarti()["url"], dati.carica_scarti()["motivo_scarto"])) == {
        "b": "Atto formale", "c": "Scartato a mano"}


def test_le_correzioni_prevalgono(monkeypatch, tmp_path):
    fb = pd.DataFrame({
        "titolo": ["A", "A", "B", "C"], "errore_segnalato": [True, True, True, False],
        "livello_allarme": [1, 1, 2, 1], "livello_allarme_corretto": [2, 5, 2, 3],
        "categoria_corretta": ["Non modificato", "Non modificato", "Europa", "Asia"]})
    et = tmp_path / "etichette.csv"
    pd.DataFrame({"url": ["c"], "urgenza": [4], "temi": ["Minori"]}).to_csv(et)
    monkeypatch.setattr(dati, "load_feedback", lambda p: fb)
    monkeypatch.setattr(dati, "PERCORSO_ETICHETTE", str(et))
    df = pd.DataFrame({"titolo": ["A", "B", "C"], "url": ["a", "b", "c"], "livello_allarme": [1, 2, 1],
                       "temi_rilevati": "", "allarme_motivo": ["", "x", ""], "Ambito_Geografico": ["Italia"] * 3})
    out = dati._applica_correzioni(df)
    assert out["livello_allarme"].tolist() == [5, 2, 4]  # l'ultima correzione vince
    assert out["allarme_motivo"].tolist() == ["Corretto a mano", "x", "Valutato a mano"]
    assert out["Ambito_Geografico"].tolist() == ["Italia", "Europa", "Italia"]
    assert out["temi_rilevati"].tolist() == ["", "", "Minori|Diritti Digitali"]


def test_etichette_a_mano_completate():
    rilevati = "Cybersicurezza|Diritti Digitali|Lavoro"
    assert dati._completa_temi("Privacy e Dati", rilevati) == "Privacy e Dati|Diritti Digitali|Lavoro"
    assert dati._completa_temi("NESSUNO", rilevati) == ""


def test_un_voto_1_non_rimette_in_vista(tmp_path, monkeypatch):
    pd.DataFrame({"url": ["a", "b", "c"], "motivo_scarto": ["Atto formale", "Atto formale", ""]}).to_csv(
        tmp_path / "x.csv", index=False)
    pd.DataFrame({"url": ["a", "b", "c"], "urgenza": [1, 2, 1], "temi": ["Lavoro", "Lavoro", "NESSUNO"]}).to_csv(
        tmp_path / "et.csv", index=False)
    monkeypatch.setattr(dati, "CARTELLA_PROCESSED", str(tmp_path))
    monkeypatch.setattr(dati, "PERCORSO_ETICHETTE", str(tmp_path / "et.csv"))
    monkeypatch.setattr(dati, "PERCORSI_ETICHETTE_COMPLETE", [])
    assert dati._leggi_processed("x")["url"].tolist() == ["b"]


def test_una_correzione_arriva_a_tutte_le_sezioni(tmp_path, monkeypatch):
    """Dal salvataggio nella tabella alle letture di ogni sezione, senza toccare il CSV."""
    monkeypatch.setattr(dati, "CARTELLA_PROCESSED", str(tmp_path))
    monkeypatch.setattr(dati, "PERCORSO_FEEDBACK", str(tmp_path / "fb.csv"))
    monkeypatch.setattr(dati, "PERCORSO_ETICHETTE", str(tmp_path / "et.csv"))
    monkeypatch.setattr(dati, "PERCORSI_ETICHETTE_COMPLETE", [])
    monkeypatch.setattr(dati, "carica_documenti_manuali", pd.DataFrame)
    vecchia = (pd.Timestamp.now() - pd.Timedelta(days=90)).strftime("%Y-%m-%d")
    csv = tmp_path / "ong_analyzed.csv"
    pd.DataFrame({"url": ["a", "b"], "titolo": ["Alfa", "Beta"], "nome_organizzazione": "AlgorithmWatch",
                  "data_pubblicazione": vecchia, "testo_completo": "", "livello_allarme": 3, "allarme_motivo": "ONG",
                  "temi_rilevati": "Lavoro", "Ambito_Geografico": "Europa", "motivo_scarto": ""}).to_csv(csv, index=False)
    pd.DataFrame({"url": ["b"], "urgenza": [2], "temi": ["Minori"]}).to_csv(tmp_path / "et.csv", index=False)
    prima = csv.read_bytes()

    def notizie_rete():
        vista = dati.prepara_master(dati.carica_dati_unificati())
        G = dati.costruisci_grafo(dati.ong_come_unificato(dati.carica_dati_ong(), vista), vista, {})
        return sorted(d["titolo"] for _, d in G.nodes(data=True) if d["group"] == "Notizia")
    assert notizie_rete() == []

    vista = dati.carica_dati_unificati()
    tabella = vista[["data", "fonte", "titolo", "ambito_geografico", "livello_allarme"]].assign(
        errore_segnalato=False, categoria_corretta="Non modificato", livello_allarme_corretto=vista["livello_allarme"])
    assert dati.correzioni_da_salvare(tabella).empty
    tabella["livello_allarme_corretto"] = 5  # nessuna spunta su "Segnala errore"
    tabella.loc[tabella["titolo"] == "Alfa", "categoria_corretta"] = "Asia"
    append_correzioni(dati.correzioni_da_salvare(tabella), dati.PERCORSO_FEEDBACK)

    ong, unificati = dati.carica_dati_ong(), dati.carica_dati_unificati().sort_values("titolo")
    assert notizie_rete() == ["Alfa", "Beta"]
    assert unificati["livello_allarme"].tolist() == [5, 5]  # vince anche sul foglio di etichette
    assert unificati["ambito_geografico"].tolist() == ["Asia", "Europa"]
    assert dati.ong_come_unificato(ong, pd.DataFrame())["livello_allarme"].tolist() == [5, 5]
    assert ong["Ambito_Geografico"].tolist() == ["Asia", "Europa"]  # posizionamento
    assert dati.carica_dati_per_analisi_temporale()["temi_rilevati"].tolist() == [
        "Lavoro", "Minori|Diritti Digitali|Lavoro"]
    assert csv.read_bytes() == prima


@pytest.mark.parametrize("giorni_fa, urgenza, dentro", [
    (29, 1, True), (31, 3, False), (31, 4, True), (179, 5, True), (181, 5, False), (None, 5, False)])
def test_finestra_della_rete(giorni_fa, urgenza, dentro):
    data = None if giorni_fa is None else (pd.Timestamp.now() - pd.Timedelta(days=giorni_fa)).date()
    df = pd.DataFrame({"data": [data], "livello_allarme": [urgenza]})
    assert dati._in_finestra(df, dati.GIORNI_RETE, dati.GIORNI_RETE_URGENTI).tolist() == [dentro]
