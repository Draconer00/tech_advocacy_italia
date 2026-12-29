"""
Confronta urgenza e scarto automatici con le notizie valutate a mano
(data/utils/etichette_2026-12.csv). Da rilanciare dopo ogni modifica alle regole:
    python nlp/valuta_urgenza.py [file di etichette]
I pesi sono stati scelti guardando queste stesse etichette, quindi il risultato
è ottimistico: alla prima prova sulle 47 di etichette_2026-12_verifica.csv la
precisione era 0,35 e non 0,62 (NLP_IMPROVEMENTS.md). Ora anche quelle, e la parte
'taratura' di etichette_2026-12_foglio3.csv, sono state usate per scegliere le regole.
"""
import glob
import os
import sys

import pandas as pd

_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from nlp.allarme import SOGLIA_RILEVANTE

ETICHETTE = os.path.join(_ROOT, 'data', 'utils', 'etichette_2026-12.csv')


def main() -> None:
    et = pd.read_csv(sys.argv[1] if len(sys.argv) > 1 else ETICHETTE, keep_default_na=False)
    file = glob.glob(os.path.join(_ROOT, 'data', 'processed', '*_analyzed.csv'))
    doc = pd.concat([pd.read_csv(p, keep_default_na=False) for p in file])
    if 'motivo_scarto' not in doc.columns:
        sys.exit("Prima esegui nlp/text_analysis.py")
    doc = doc[['url', 'livello_allarme', 'motivo_scarto']].drop_duplicates('url')
    d = et.merge(doc, on='url', how='inner')
    print(f"{len(d)} notizie su {len(et)} trovate nei dati processati")

    da_scartare = (d['urgenza'] == 1) & (d['temi'] == 'NESSUNO')
    scartate = d['motivo_scarto'] != ''
    print(f"Scarto: {(scartate & da_scartare).sum()} su {da_scartare.sum()} da scartare; "
          f"rilevanti perse: {(scartate & (d['urgenza'] >= SOGLIA_RILEVANTE)).sum()}")

    m = d[~scartate]
    previste, vere = m['livello_allarme'] >= SOGLIA_RILEVANTE, m['urgenza'] >= SOGLIA_RILEVANTE
    print(f"Rilevanti (da {SOGLIA_RILEVANTE} in su): precisione {(previste & vere).sum() / previste.sum():.2f}, "
          f"richiamo {(previste & vere).sum() / vere.sum():.2f}")
    print(f"Correlazione di Spearman: {m['livello_allarme'].corr(m['urgenza'], method='spearman'):.2f}; "
          f"entro 1 punto: {((m['livello_allarme'] - m['urgenza']).abs() <= 1).mean():.0%}")
    print(pd.crosstab(m['livello_allarme'], m['urgenza'], rownames=['regole'], colnames=['voto']))


if __name__ == '__main__':
    main()
