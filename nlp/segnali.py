"""
Analisi dei segnali (data/raw/segnali_sample.csv): temi e confronto con le notizie.
Da eseguire dopo nlp/text_analysis.py, di cui usa i documenti già analizzati.

I segnali non sono verificati: niente urgenza, e nessun peso su mappe e andamenti.

Un segnale è collegato a una notizia quando parlano dello stesso fatto secondo le
regole di nlp/fatti.py. Conta la prima notizia uscita: se è successiva il segnale
l'ha anticipata, altrimenti il radar la conosceva già. L'abbinamento può sbagliare.
"""
import glob
import json
import os
import sys

import pandas as pd

_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path[:0] = [_ROOT, os.path.join(_ROOT, 'nlp')]
from nlp.deduplication import get_embedding_model
from nlp.fatti import coppie_candidate, coppie_confermate
from nlp.rilevanza import motivo_scarto
from nlp.theme_matching import carica_temi, rileva_temi_batch, serializza
from utils.logger_config import setup_logger

logger = setup_logger(__name__)

RAW = os.path.join(_ROOT, 'data', 'raw', 'segnali_sample.csv')
PROCESSED = os.path.join(_ROOT, 'data', 'processed')
# Nome diverso da *_analyzed.csv: così nessuna analisi lo legge come notizia.
OUTPUT = os.path.join(PROCESSED, 'segnali.csv')
# Più bassa che tra notizie, perché un post cita il fatto con altre parole. Scelta leggendo le
# coppie del 29/12/2026: l'unica vera stava a 0,75, la prima sbagliata a 0,56.
SOGLIE = ((0.60, 0.45), (0.70, 0.33))
COLONNE = ['url', 'titolo', 'testo_completo', 'data', 'origine', 'editore']


def _leggi(percorso: str) -> pd.DataFrame:
    return pd.read_csv(percorso, dtype=str, keep_default_na=False)


def carica_notizie() -> pd.DataFrame:
    """Tutte le notizie non scartate, nelle colonne usate da nlp/fatti.py."""
    parti = []
    for percorso in sorted(glob.glob(os.path.join(PROCESSED, '*_analyzed.csv'))):
        df = _leggi(percorso)
        df = df[df['motivo_scarto'] == '']
        nome = os.path.basename(percorso).removesuffix('_analyzed.csv')
        editore = df.get('nome_organizzazione', df.get('nome_testata', pd.Series('', index=df.index)))
        parti.append(df.assign(data=df['data_pubblicazione'], origine=nome, editore=editore)[COLONNE])
    return pd.concat(parti, ignore_index=True) if parti else pd.DataFrame(columns=COLONNE)


def collega_notizie(segnali: pd.DataFrame, notizie: pd.DataFrame, modello) -> list[list[dict]]:
    """Per ogni segnale le notizie sullo stesso fatto, dalla prima uscita. `giorni` è
    positivo se la notizia è uscita dopo il segnale."""
    s = segnali.assign(data=segnali['data_pubblicazione'], origine='segnali', editore=segnali['persona'])[COLONNE]
    tutte = pd.concat([s, notizie[COLONNE]], ignore_index=True)
    # I segnali vengono per primi, quindi in ogni coppia mista il segnale è il primo.
    miste = [c for c in coppie_candidate(tutte) if c[0] < len(s) <= c[1]]
    date = pd.to_datetime(tutte['data'], errors='coerce', format='mixed', utc=True).dt.normalize()
    trovate: list[list[dict]] = [[] for _ in range(len(s))]
    for i, j in coppie_confermate(tutte, miste, modello, SOGLIE):
        r = tutte.iloc[j]
        trovate[i].append({'url': r['url'], 'titolo': r['titolo'], 'fonte': r['editore'] or r['origine'],
                           'data': f'{date[j]:%Y-%m-%d}', 'giorni': int((date[j] - date[i]).days)})
    return [sorted(v, key=lambda n: n['giorni']) for v in trovate]


def main() -> None:
    if not os.path.exists(RAW):
        logger.info('Nessun segnale raccolto')
        return
    df = _leggi(RAW).sort_values('data_scraping', kind='stable').drop_duplicates('url', keep='last').reset_index(drop=True)
    modello = get_embedding_model()
    temi = [serializza(m) for m in rileva_temi_batch(df['testo_completo'].tolist(), carica_temi(), modello,
                                                     titoli=df['titolo'].tolist())]
    df['temi_rilevati'], df['temi_dettaglio'] = [t[0] for t in temi], [t[1] for t in temi]
    df['motivo_scarto'] = [motivo_scarto(t, x) for t, x in zip(df['titolo'], df['temi_rilevati'])]
    notizie = collega_notizie(df, carica_notizie(), modello)
    df['notizie'] = [json.dumps(n, ensure_ascii=False) for n in notizie]
    df.to_csv(OUTPUT, index=False)
    logger.info('Segnali: %d, %d scartati, %d collegati a una notizia, %d in anticipo', len(df),
                (df['motivo_scarto'] != '').sum(), sum(map(bool, notizie)), sum(1 for n in notizie if n and n[0]['giorni'] > 0))


if __name__ == '__main__':
    main()
