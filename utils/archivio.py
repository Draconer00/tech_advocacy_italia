"""
Sincronizza data/raw con l'archivio persistente (clone del repo dati privato).

Uso: python utils/archivio.py <cartella_archivio>

Ogni *_sample.csv diventa l'unione delle due parti, scritta in entrambe.
Append-only: a parità di (url, hash_contenuto) vince la riga già in archivio,
quindi restano la prima data di raccolta e tutte le versioni di un testo.
Un CSV illeggibile o senza le colonne chiave interrompe tutto prima di scrivere.
"""
import os
import sys
from pathlib import Path

import pandas as pd

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
CHIAVE = ["url", "hash_contenuto"]


def _leggi(percorso: Path) -> pd.DataFrame:
    # Tutto come testo: nessun valore grezzo viene reinterpretato o riformattato.
    df = pd.read_csv(percorso, dtype=str, keep_default_na=False)
    mancanti = [c for c in CHIAVE if c not in df.columns]
    if mancanti:
        raise ValueError(f"{percorso}: colonne mancanti {mancanti}")
    return df


def unisci(archivio: pd.DataFrame, nuovi: pd.DataFrame) -> pd.DataFrame:
    """Righe d'archivio intatte e nello stesso ordine, più le sole righe inedite."""
    viste = set(archivio[CHIAVE].itertuples(index=False, name=None))
    inedite = [k not in viste for k in nuovi[CHIAVE].itertuples(index=False, name=None)]
    aggiunte = nuovi[inedite].drop_duplicates(subset=CHIAVE, keep="first")
    return pd.concat([archivio, aggiunte], ignore_index=True).fillna("")


def _scrivi(df: pd.DataFrame, percorso: Path) -> None:
    # Scrittura atomica: un'interruzione non lascia mai un CSV troncato.
    tmp = percorso.with_suffix(".tmp")
    df.to_csv(tmp, index=False, encoding="utf-8", lineterminator="\n")
    os.replace(tmp, percorso)


def sincronizza(raw: Path, archivio: Path) -> dict[str, tuple[int, int]]:
    """Ritorna {file: (righe totali, righe nuove per l'archivio)}."""
    if not archivio.is_dir():
        raise FileNotFoundError(f"Archivio non trovato: {archivio}")
    raw.mkdir(parents=True, exist_ok=True)

    risultati = {}
    for nome in sorted({p.name for d in (raw, archivio) for p in d.glob("*_sample.csv")}):
        parti = [_leggi(d / nome) if (d / nome).exists() else None for d in (archivio, raw)]
        vecchi, nuovi = parti
        if vecchi is None:
            vecchi = nuovi.iloc[0:0]
        unito = vecchi if nuovi is None else unisci(vecchi, nuovi)
        risultati[nome] = (unito, len(unito) - len(vecchi))

    # Senza questo, git su Windows cambierebbe gli a capo dentro i testi grezzi.
    (archivio / ".gitattributes").write_bytes(b"*.csv -text\n")
    for nome, (unito, _) in risultati.items():
        _scrivi(unito, archivio / nome)
        _scrivi(unito, raw / nome)
    return {nome: (len(unito), nuove) for nome, (unito, nuove) in risultati.items()}


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Uso: python utils/archivio.py <cartella_archivio>")
    for file, (totale, nuove) in sincronizza(RAW, Path(sys.argv[1])).items():
        print(f"{file}: {totale} righe (+{nuove})")
