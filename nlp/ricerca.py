"""
Analisi degli articoli scientifici (data/raw/ricerca_sample.csv): temi e
collegamento con le ONG monitorate. Da eseguire dopo nlp/text_analysis.py, di
cui usa i documenti delle ONG già analizzati.

Gli articoli restano separati dalle notizie e non hanno un'urgenza.

Un articolo si collega a un'ONG per due motivi, sempre indicati:
  cita    il testo completo nomina l'ONG (ricerca di OpenAlex, senza la frase esatta)
  affine  ha un tema specifico in comune con un documento dell'ONG e la somiglianza
          di significato è almeno SOGLIA. È una stima: non dice che l'ONG conosce lo studio.
"""
import json
import os
import sys

import numpy as np
import pandas as pd

_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path[:0] = [_ROOT, os.path.join(_ROOT, 'nlp')]
from nlp.deduplication import get_embedding_model
from nlp.theme_matching import TEMA_GENERALE, TEMI_TRASVERSALI, carica_temi, rileva_temi_batch, serializza
from scrapers.scraper_ong import NON_ONG
from utils.logger_config import setup_logger

logger = setup_logger(__name__)

RAW = os.path.join(_ROOT, 'data', 'raw', 'ricerca_sample.csv')
ONG = os.path.join(_ROOT, 'data', 'processed', 'ong_analyzed.csv')
# Nome diverso da *_analyzed.csv: gli script che misurano le notizie non devono leggerlo.
OUTPUT = os.path.join(_ROOT, 'data', 'processed', 'ricerca_articoli.csv')
# Scelta leggendo i collegamenti su 290 articoli: sotto 0,65 molti sono casuali.
SOGLIA = 0.65
MAX_AFFINI = 3
INIZIO_TESTO = 400


def _specifici(temi: str) -> set[str]:
    return set(temi.split('|')) - TEMI_TRASVERSALI - {TEMA_GENERALE, ''}


def unisci_versioni(df: pd.DataFrame) -> pd.DataFrame:
    """Una riga per articolo: l'ultima versione, con le citazioni trovate in tutte."""
    citate = df.groupby('url')['ong_citate'].agg(lambda v: '|'.join(sorted({o for x in v for o in x.split('|') if o})))
    df = df.sort_values('data_scraping').drop_duplicates('url', keep='last').reset_index(drop=True)
    return df.assign(ong_citate=df['url'].map(citate))


def documenti_ong(df: pd.DataFrame) -> pd.DataFrame:
    """Documenti delle sole ONG, senza scarti, newsletter e annunci."""
    return df[(df['motivo_scarto'] == '') & ~df['tipo_organizzazione'].isin(NON_ONG)
              & ~df['allarme_motivo'].str.contains('Informativo')].reset_index(drop=True)


def collega(articoli: pd.DataFrame, ong: pd.DataFrame, somiglianze: np.ndarray) -> list[list[dict]]:
    """Per ogni articolo le ONG collegate: prima quelle citate, poi le più affini."""
    temi_ong = [_specifici(t) for t in ong['temi_rilevati']]
    risultato = []
    for i, r in enumerate(articoli.itertuples()):
        citate = [o for o in r.ong_citate.split('|') if o]
        temi, affini = _specifici(r.temi_rilevati), {}
        for j in np.argsort(-somiglianze[i]):
            if somiglianze[i, j] < SOGLIA or len(affini) == MAX_AFFINI:
                break
            nome, comuni = ong['nome_organizzazione'][j], temi & temi_ong[j]
            if comuni and nome not in affini:
                affini[nome] = {'ong': nome, 'motivo': 'affine', 'tema': ', '.join(sorted(comuni)),
                                'titolo': ong['titolo'][j], 'url': ong['url'][j],
                                'somiglianza': round(float(somiglianze[i, j]), 2)}
        risultato.append([{'ong': o, 'motivo': 'cita'} for o in citate] + list(affini.values()))
    return risultato


def _vettori(df: pd.DataFrame, modello) -> np.ndarray:
    testi = [f'{t}. {x.removeprefix(t)[:INIZIO_TESTO]}' for t, x in zip(df['titolo'], df['testo_completo'])]
    return modello.encode(testi, normalize_embeddings=True)


def main() -> None:
    if not os.path.exists(RAW):
        logger.info('Nessun articolo scientifico raccolto')
        return
    df = unisci_versioni(pd.read_csv(RAW, dtype=str, keep_default_na=False))
    modello = get_embedding_model()
    temi = [serializza(m) for m in rileva_temi_batch(df['testo_completo'].tolist(), carica_temi(), modello,
                                                     titoli=df['titolo'].tolist())]
    df['temi_rilevati'], df['temi_dettaglio'] = [t[0] for t in temi], [t[1] for t in temi]
    df['motivo_scarto'] = ['' if t else 'Fuori dai temi del radar' for t in df['temi_rilevati']]

    if os.path.exists(ONG):
        ong = documenti_ong(pd.read_csv(ONG, dtype=str, keep_default_na=False))
        collegate = collega(df, ong, _vettori(df, modello) @ _vettori(ong, modello).T)
    else:
        logger.warning('%s non trovato: restano solo le citazioni', ONG)
        collegate = [[{'ong': o, 'motivo': 'cita'} for o in c.split('|') if o] for c in df['ong_citate']]
    df['ong_collegate'] = [json.dumps(c, ensure_ascii=False) for c in collegate]
    df.to_csv(OUTPUT, index=False)
    logger.info('Ricerca: %d articoli, %d fuori tema, %d collegati a un\'ONG', len(df),
                (df['motivo_scarto'] != '').sum(), sum(1 for c in collegate if c))


if __name__ == '__main__':
    main()
