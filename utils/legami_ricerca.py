"""
Registro delle revisioni ai legami paper-ONG fatte nella scheda "Ricerca e ONG".

Si aggiunge soltanto: per ogni coppia articolo-ONG vale l'ultima riga. La colonna
`proposta` dice cosa aveva proposto il radar in quel momento, così le revisioni
serviranno anche a misurare quanto le proposte sono corrette.
"""
import csv
import os
from datetime import datetime

import pandas as pd

PERCORSO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'data', 'utils', 'legami_ricerca.csv'))
COLONNE = ['timestamp', 'url', 'titolo', 'ong', 'stato', 'proposta']
# '' annulla la revisione: il legame torna una semplice proposta.
STATI = ('confermato', 'rimosso', '')


def carica_revisioni(percorso: str = PERCORSO) -> dict[tuple[str, str], str]:
    """(url, ong) -> ultimo stato assegnato a mano."""
    if not os.path.exists(percorso):
        return {}
    df = pd.read_csv(percorso, dtype=str, keep_default_na=False)
    return {(r.url, r.ong): r.stato for r in df.itertuples()}


def salva_revisioni(righe: list[dict], percorso: str = PERCORSO) -> None:
    for r in righe:
        if r['stato'] not in STATI:
            raise ValueError(f"Stato non valido: {r['stato']}")
    nuovo = not os.path.exists(percorso)
    adesso = datetime.now().isoformat(timespec='seconds')
    with open(percorso, 'a', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, COLONNE)
        if nuovo:
            w.writeheader()
        w.writerows({'timestamp': adesso, **r} for r in righe)
