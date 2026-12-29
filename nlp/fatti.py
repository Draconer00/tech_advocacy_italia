"""
Riconosce le notizie che parlano dello stesso fatto (es. la stessa multa data da
un'autorità e da un'ONG) e assegna loro un codice comune, colonna `fatto`.

Due notizie sono sullo stesso fatto se valgono tutte queste condizioni:
  - escono a non più di GIORNI di distanza;
  - i titoli hanno in comune parole rare nel radar (nomi, sigle, cifre);
  - titolo e inizio del testo si somigliano (embedding multilingue);
  - non sono numeri diversi della stessa serie, né sanzioni di importo diverso.

I documenti non vengono uniti né cancellati e ognuno tiene la propria urgenza: la
dashboard mostra per prima la notizia più urgente e sotto le altre.
"""
import hashlib
import math
import re
from collections import Counter

import pandas as pd

from nlp.allarme import importo_sanzione

GIORNI = 14
PAROLA_RARA = 10   # al massimo in tanti titoli
PESO_MINIMO = 9    # somma dei pesi (rarità) delle parole in comune: almeno due rare
INIZIO_TESTO = 300
# (somiglianza minima, quota minima del titolo più breve in comune). Scelte
# controllando a mano le coppie del 29/12/2026. Una fonte sola usa spesso titoli
# simili per notizie diverse, quindi lì serve di più.
SOGLIE_FONTI_DIVERSE = ((0.60, 0.45), (0.75, 0.33))
SOGLIE_STESSA_FONTE = ((0.75, 0.35),)

# Atti numerati e raccolte: titoli quasi uguali, contenuti diversi.
FONTI_DI_ATTI = {'agcom', 'gazzetta_ufficiale', 'eurlex', 'cjeu', 'senato', 'consultazioni_ue', 'rss_eu'}
_MESI = r"gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|settembre|ottobre|novembre|dicembre"
_SERIE = re.compile(r"^(?:importa? ai|(?:il|the) download|sintesi riepilogativa|edri-gram|newsletter)\b|webinar|advent reading|documenti preparatori", re.I)
_PAROLE = re.compile(r"[^\W_]{4,}|\d{3,}")


def _parole(titolo: str) -> set[str]:
    return {p for p in _PAROLE.findall(titolo.lower()) if not re.fullmatch(rf"(?:19|20)\d\d|{_MESI}", p)}


def _importi_diversi(a: str, b: str) -> bool:
    x, y = importo_sanzione(a), importo_sanzione(b)
    return bool(x and y and abs(x - y) > 0.1 * max(x, y))


def coppie_candidate(df: pd.DataFrame) -> list[tuple[int, int, float, bool]]:
    """(posizione, posizione, quota di titolo in comune, stessa fonte) delle coppie
    che superano i controlli sui titoli. Colonne: titolo, data, origine, editore."""
    titoli = df['titolo'].fillna('').astype(str).tolist()
    origini, editori = df['origine'].tolist(), df['editore'].tolist()
    date = pd.to_datetime(df['data'], errors='coerce', format='mixed', utc=True)
    parole = [_parole(t) for t in titoli]
    freq = Counter(p for s in parole for p in s)
    peso = {p: math.log(len(df) / n) for p, n in freq.items()}

    contenenti: dict[str, list[int]] = {}
    for i, s in enumerate(parole):
        for p in s:
            if 2 <= freq[p] <= PAROLA_RARA:
                contenenti.setdefault(p, []).append(i)
    comuni = Counter((i, j) for pos in contenenti.values() for k, i in enumerate(pos) for j in pos[k + 1:])

    coppie = []
    for i, j in sorted(comuni):
        if pd.isna(date.iloc[i]) or pd.isna(date.iloc[j]) or abs((date.iloc[i] - date.iloc[j]).days) > GIORNI:
            continue
        stessa = (origini[i], editori[i]) == (origini[j], editori[j])
        if origini[i] == origini[j] in FONTI_DI_ATTI or stessa and _SERIE.search(titoli[i]) and _SERIE.search(titoli[j]):
            continue
        comune = sum(peso[p] for p in parole[i] & parole[j])
        quota = comune / min(sum(peso[p] for p in parole[k]) for k in (i, j))
        minima = min(q for _, q in (SOGLIE_STESSA_FONTE if stessa else SOGLIE_FONTI_DIVERSE))
        if comune >= PESO_MINIMO and quota >= minima and not _importi_diversi(titoli[i], titoli[j]):
            coppie.append((i, j, quota, stessa))
    return coppie


def coppie_confermate(df: pd.DataFrame, coppie: list[tuple[int, int, float, bool]], modello,
                      soglie=SOGLIE_FONTI_DIVERSE) -> list[tuple[int, int]]:
    """Le coppie candidate che si somigliano anche nel significato. `soglie` vale tra fonti diverse."""
    usate = sorted({k for i, j, *_ in coppie for k in (i, j)})
    testi = []
    for k in usate:
        titolo, testo = str(df['titolo'].iloc[k]), str(df['testo_completo'].iloc[k])
        testi.append(f"{titolo}. {testo.removeprefix(titolo).strip()[:INIZIO_TESTO]}")
    vettori = dict(zip(usate, modello.encode(testi, normalize_embeddings=True, show_progress_bar=False))) if usate else {}
    return [(i, j) for i, j, quota, stessa in coppie
            if any(float(vettori[i] @ vettori[j]) >= s and quota >= q
                   for s, q in (SOGLIE_STESSA_FONTE if stessa else soglie))]


def assegna_fatti(df: pd.DataFrame, modello) -> pd.Series:
    """Codice del fatto per ogni riga, '' se nessun'altra notizia ne parla.
    Colonne richieste: url, titolo, testo_completo, data, origine (file), editore."""
    coppie = coppie_confermate(df, coppie_candidate(df), modello)
    usate = sorted({k for coppia in coppie for k in coppia})
    capo = {k: k for k in usate}

    def radice(k: int) -> int:
        while capo[k] != k:
            k = capo[k]
        return k

    for i, j in coppie:
        a, b = sorted((radice(i), radice(j)))
        capo[b] = a
    quanti = Counter(radice(k) for k in usate)
    codici = [''] * len(df)
    for k in usate:
        if quanti[radice(k)] > 1:
            codici[k] = hashlib.md5(str(df['url'].iloc[radice(k)]).encode()).hexdigest()[:10]
    return pd.Series(codici, index=df.index)
