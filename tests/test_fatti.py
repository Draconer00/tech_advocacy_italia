import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path[:0] = [str(Path(__file__).resolve().parent.parent), str(Path(__file__).resolve().parent.parent / "app")]
import dati
import tema
from nlp.fatti import assegna_fatti


class ModelloFinto:
    """Tutti i testi si somigliano: decidono solo i controlli su titoli, date e importi."""
    def encode(self, testi, **_):
        return np.ones((len(testi), 1))


def _fatti(*righe):
    """righe: (titolo, data, origine, editore), più notizie qualunque che rendono rare le parole."""
    altre = [(f"parola{i} qualunque{i} notizia{i}", "2026-10-12", "feeds", "X") for i in range(300)]
    df = pd.DataFrame([*righe, *altre], columns=['titolo', 'data', 'origine', 'editore'])
    df['url'] = [f"https://x/{i}" for i in range(len(df))]
    df['testo_completo'] = ''
    return assegna_fatti(df, ModelloFinto()).tolist()[:len(righe)]


NOYB = ("Privacy win: Norwegian Authority fines Microsoft's Xandr € 8.5 Million", "2026-10-12", "ong", "noyb")


def test_stessa_multa_da_due_fonti():
    a, b = _fatti(NOYB, ("Norwegian DPA fines Xandr EUR 8 600 000", "Fri, 16 Oct 2026 10:00:00 +0000", "rss_eu", ""))
    assert a and a == b


def test_date_lontane_o_importi_diversi_non_si_uniscono():
    assert _fatti(NOYB, ("Norwegian DPA fines Xandr EUR 8 600 000", "2026-11-20", "rss_eu", "")) == ['', '']
    assert _fatti(NOYB, ("Norwegian DPA fines Xandr EUR 200 000", "2026-10-16", "rss_eu", "")) == ['', '']


def test_atti_numerati_e_serie_non_si_uniscono():
    assert _fatti(("Determina Vodafone Fastweb 80/26", "2026-10-12", "agcom", ""),
                  ("Determina Vodafone Fastweb 86/26", "2026-10-12", "agcom", "")) == ['', '']
    assert _fatti(("Importa AI 484: robotica Huawei", "2026-10-12", "feeds", "Import AI"),
                  ("Importa AI 483: robotica Huawei", "2026-10-05", "feeds", "Import AI")) == ['', '']


def test_senza_coppie_nessun_fatto():
    assert _fatti(NOYB) == ['']


def _master():
    base = {c: '' for c in dati.COLONNE_UNIFICATE} | {'entita': [], 'data': '2026-10-12', 'categoria': 'Stampa'}
    return dati.prepara_master(pd.DataFrame([
        base | {'titolo': 'Breve', 'url': 'https://a', 'fonte': 'A', 'livello_allarme': 1, 'fatto': 'f', 'data': '2026-10-16'},
        base | {'titolo': 'Altro', 'url': 'https://b', 'fonte': 'B', 'livello_allarme': 3},
        base | {'titolo': 'Multa', 'url': 'https://c', 'fonte': 'C', 'livello_allarme': 4, 'fatto': 'f'},
    ]))


def test_la_scheda_mostra_la_piu_urgente_e_sotto_le_altre():
    html = tema.doc_cards(_master(), raggruppa=True)
    assert html.count('<article') == 2
    assert html.index('Multa') < html.index("Un'altra notizia sullo stesso fatto") < html.index('Breve') < html.index('Altro')


def test_senza_raggruppare_restano_tutte():
    assert tema.doc_cards(_master()).count('<article') == 3
