"""
Ricerca per parole nelle notizie (pagina "Cerca notizie").

Funzioni pure, senza Streamlit. La ricerca è letterale e spiegabile: ogni
risultato contiene le parole cercate, o un equivalente dell'elenco modificabile
data/utils/equivalenti.csv, e l'estratto mostra dove.

Regole:
- più parole devono esserci tutte; tra virgolette vale la frase esatta;
- "sanzioni" trova anche "sanzione" (vocale finale), "sanzion" trova entrambe;
- le parole sotto le 5 lettere valgono solo intere; "AI" e "IA" solo maiuscole,
  altrimenti "ai" troverebbe la preposizione;
- accenti, maiuscole e tipo di apostrofo non contano.
"""
from __future__ import annotations

import csv
import html
import os
import re
import unicodedata
from dataclasses import dataclass

import pandas as pd

PERCORSO_EQUIVALENTI = os.path.join(os.path.dirname(__file__), '..', 'data', 'utils', 'equivalenti.csv')
CAMPI = ('titolo', 'titolo_originale', 'testo')
LUNGHEZZA_ESTRATTO = 260

_SIGLE_MAIUSCOLE = {'ai', 'ia'}
_VUOTE = set("""a al allo alla alle agli all con da dal dalla dei del della delle degli di e ed gli i il in la le lo
 nel nella nelle negli o per su sul sulla sulle sui tra fra un una uno the of and or in on for to""".split())
_VIRGOLETTE = re.compile(r'"([^"]+)"')


@dataclass(frozen=True)
class Concetto:
    """Una parte della domanda e i modi di dirla: basta trovarne uno."""
    testo: str
    esatto: bool = False
    equivalenti: tuple[str, ...] = ()


# --- TESTO ---------------------------------------------------------------------
def _base(c: str) -> str:
    if c in '’‘ʼ`´':
        return "'"
    if c in '“”«»„':
        return '"'
    semplice = unicodedata.normalize('NFD', c)[0].lower()
    return semplice if len(semplice) == 1 else c


def normalizza(testo: str) -> str:
    """Minuscole senza accenti. Conserva la lunghezza: le posizioni valgono anche nell'originale."""
    return testo.translate({ord(c): _base(c) for c in set(testo)})


def _parola(p: str) -> str:
    if len(p) < 5:
        return re.escape(p) + r'(?!\w)'
    if p[-1] in 'aeio':
        return re.escape(p[:-1]) + r'[aeio]{1,2}s?(?!\w)'
    return re.escape(p) + r'\w*'


def _modello(termine: str, esatto: bool = False) -> str:
    parole = normalizza(termine).split()
    if esatto:
        return r'(?<!\w)' + r'\s+'.join(map(re.escape, parole)) + r'(?!\w)'
    return r'(?<!\w)' + r'[\s\-]+'.join(map(_parola, parole))


def _solo_maiuscolo(termine: str) -> bool:
    return normalizza(termine) in _SIGLE_MAIUSCOLE


def _posizioni(concetto: Concetto, originale: str, normale: str) -> list[tuple[int, int]]:
    termini = (concetto.testo, *concetto.equivalenti)
    minuscoli = [_modello(t, concetto.esatto) for t in termini if not _solo_maiuscolo(t)]
    sigle = [re.escape(t.upper()) for t in termini if _solo_maiuscolo(t)]
    trovate = [m.span() for m in re.finditer('|'.join(minuscoli), normale)] if minuscoli else []
    if sigle:
        trovate += [m.span() for m in re.finditer(rf'(?<!\w)(?:{"|".join(sigle)})(?!\w)', originale)]
    return sorted(trovate)


# --- DOMANDA -------------------------------------------------------------------
def carica_equivalenti(percorso: str = PERCORSO_EQUIVALENTI) -> list[list[str]]:
    """Gruppi di termini che indicano la stessa cosa, per esempio in italiano e in inglese."""
    if not os.path.exists(percorso):
        return []
    with open(percorso, encoding='utf-8-sig', newline='') as f:
        gruppi = [[t.strip() for t in (r.get('termini') or '').split('|') if t.strip()] for r in csv.DictReader(f)]
    return [g for g in gruppi if len(g) > 1]


def analizza(domanda: str, gruppi: list[list[str]]) -> list[Concetto]:
    """Scompone la domanda: frasi tra virgolette, espressioni con equivalenti, parole singole."""
    # Le virgolette tipografiche diventano semplici; maiuscole e accenti restano per mostrarli.
    resto = ''.join('"' if _base(c) == '"' else c for c in unicodedata.normalize('NFC', domanda))
    concetti = [Concetto(' '.join(f.split()), esatto=True) for f in _VIRGOLETTE.findall(resto) if f.strip()]
    resto = _VIRGOLETTE.sub(' ', resto).replace('"', ' ')

    parole = resto.split()
    # "sanzioni ai dirigenti": in mezzo alla frase e minuscolo è una preposizione, non la sigla.
    preposizione = {i for i, p in enumerate(parole) if p == 'ai' and 0 < i < len(parole) - 1
                    and normalizza(parole[i + 1]) != 'act'}
    resto = ' '.join(p for i, p in enumerate(parole) if i not in preposizione)

    termini = sorted(((t, g) for g in gruppi for t in g), key=lambda x: (-len(x[0].split()), -len(x[0])))
    for termine, gruppo in termini:
        m = re.search(_modello(termine) + r'(?!\w)', normalizza(resto))
        if m:
            altri = tuple(t for t in gruppo if normalizza(t) != normalizza(termine))
            concetti.append(Concetto(resto[m.start():m.end()], equivalenti=altri))
            resto = f'{resto[:m.start()]} {resto[m.end():]}'

    singole = [p.strip('.,;:!?()[]') for p in resto.split()]
    singole = [p for p in singole if re.search(r'\w', p)]
    piene = [p for p in singole if normalizza(p) not in _VUOTE]
    if not piene and not concetti:
        piene = singole
    return concetti + [Concetto(p) for p in piene]


def senza_equivalenti(concetti: list[Concetto], esclusi) -> list[Concetto]:
    return [Concetto(c.testo, c.esatto, tuple(e for e in c.equivalenti if e not in set(esclusi))) for c in concetti]


# --- RICERCA -------------------------------------------------------------------
def prepara(df: pd.DataFrame) -> pd.DataFrame:
    """Aggiunge i testi normalizzati, da calcolare una volta sola."""
    df = df.reset_index(drop=True).copy()
    if 'articolo' in df.columns:  # dove il feed lo dà, si cerca nell'articolo intero
        df['testo'] = (df['testo'].fillna('') + ' ' + df['articolo'].fillna('')).str.strip()
    for campo in CAMPI:
        df[campo] = (df[campo].fillna('').astype(str).map(lambda t: unicodedata.normalize('NFC', t))
                     if campo in df.columns else '')
        df[f'_{campo}'] = df[campo].map(normalizza)
    return df


def _evidenzia(testo: str, posizioni: list[tuple[int, int]]) -> str:
    pezzi, fine = [], 0
    for a, b in sorted(posizioni):
        if a < fine:
            continue
        pezzi += [html.escape(testo[fine:a]), '<mark>', html.escape(testo[a:b]), '</mark>']
        fine = b
    return ''.join(pezzi) + html.escape(testo[fine:])


def _estratto(testo: str, per_concetto: list[list[tuple[int, int]]]) -> str:
    """Il brano che contiene più parti della domanda, con le parole evidenziate."""
    tutte = sorted((a, b, i) for i, pos in enumerate(per_concetto) for a, b in pos)
    inizio = 0
    if tutte:
        def quanti(da):
            return len({i for a, b, i in tutte if a >= da and b <= da + LUNGHEZZA_ESTRATTO - 60})
        primo = max((a for a, _, _ in tutte), key=lambda a: (quanti(a), -a))
        inizio = max(0, primo - 60)
    fine = min(len(testo), inizio + LUNGHEZZA_ESTRATTO)
    if inizio:
        spazio = testo.find(' ', inizio, inizio + 30)
        inizio = spazio + 1 if spazio >= 0 else inizio
    if fine < len(testo):
        spazio = testo.rfind(' ', fine - 30, fine)
        fine = spazio if spazio > inizio else fine
    dentro = [(a - inizio, b - inizio) for a, b, _ in tutte if a >= inizio and b <= fine]
    brano = _evidenzia(testo[inizio:fine], dentro)
    return f'{"…" if inizio else ""}{brano}{"…" if fine < len(testo) else ""}' if brano.strip() else ''


def _estratto_senza_titolo(r: dict, per_concetto: list[list[tuple[int, int]]]) -> str:
    """Molti testi iniziano ripetendo il titolo, già visibile nella scheda: si parte da dopo."""
    salta = len(r['titolo']) if r['titolo'] and r['_testo'].startswith(r['_titolo']) else 0
    salta += len(r['testo'][salta:]) - len(r['testo'][salta:].lstrip(' .:-–—\n\r\t'))
    return _estratto(r['testo'][salta:], [[(a - salta, b - salta) for a, b in pos if a >= salta]
                                          for pos in per_concetto])


def cerca(indice: pd.DataFrame, concetti: list[Concetto]) -> pd.DataFrame:
    """Notizie che contengono tutti i concetti: prima quelle che li hanno nel titolo, poi le più recenti."""
    righe = []
    for i, r in enumerate(indice[[*CAMPI, *(f'_{c}' for c in CAMPI)]].to_dict('records') if concetti else []):
        pos = {campo: [_posizioni(c, r[campo], r[f'_{campo}']) for c in concetti] for campo in CAMPI}
        if not all(any(pos[campo][n] for campo in CAMPI) for n in range(len(concetti))):
            continue
        righe.append({
            'i': i,
            'nel_titolo': all(pos['titolo'][n] or pos['titolo_originale'][n] for n in range(len(concetti))),
            'titolo_html': _evidenzia(r['titolo'], sum(pos['titolo'], [])),
            'originale_html': _evidenzia(r['titolo_originale'], sum(pos['titolo_originale'], [])),
            'estratto_html': _estratto_senza_titolo(r, pos['testo']),
        })
    trovate = pd.DataFrame(righe, columns=['i', 'nel_titolo', 'titolo_html', 'originale_html', 'estratto_html'])
    out = indice.iloc[trovate['i'].astype(int)].reset_index(drop=True)
    out = pd.concat([out, trovate.drop(columns='i')], axis=1)
    out['nel_titolo'] = out['nel_titolo'].astype(bool)
    out['_data'] = pd.to_datetime(out['data'], errors='coerce')
    return (out.sort_values(['nel_titolo', '_data'], ascending=[False, False], na_position='last', kind='stable')
            .drop(columns='_data').reset_index(drop=True))
