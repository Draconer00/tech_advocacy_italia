"""
Caricamento e preparazione dei dati per la dashboard e per l'export HTML.

Funzioni pure (nessuna dipendenza da Streamlit): la dashboard le avvolge in
st.cache_data, app/export_html.py le chiama direttamente. Così le due viste
leggono esattamente gli stessi dati con la stessa logica.

Sola lettura sui dataset: l'unica scrittura è ong_posizioni_permanenti.csv,
e solo se il chiamante passa salva=True (la dashboard sì, l'export no).
"""
from __future__ import annotations

import ast
import logging
import json
import os
import sys
from datetime import datetime

import numpy as np
import pandas as pd

CARTELLA_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if CARTELLA_ROOT not in sys.path:
    sys.path.insert(0, CARTELLA_ROOT)

from scrapers.scraper_ong import NON_ONG, PROFILI_ONG  # noqa: E402
from utils.feedback_schema import load_feedback  # noqa: E402
from utils.legami_ricerca import STATI as STATI_LEGAME  # noqa: E402
from utils.ong_manual_entries import carica_documenti_manuali  # noqa: E402
from nlp.allarme import SOGLIA_IMPORTANTE  # noqa: E402
from nlp.theme_matching import TEMA_GENERALE, TEMI_TRASVERSALI, carica_temi as carica_temi_registro, carica_registro_temi  # noqa: E402

log = logging.getLogger(__name__)

CARTELLA_PROCESSED = os.path.join(CARTELLA_ROOT, 'data', 'processed')
CARTELLA_RAW = os.path.join(CARTELLA_ROOT, 'data', 'raw')
PERCORSO_FEEDBACK = os.path.join(CARTELLA_PROCESSED, 'training_data_feedback.csv')
PERCORSO_ETICHETTE = os.path.join(CARTELLA_ROOT, 'data', 'utils', 'etichette_2026-12.csv')
# Secondo e terzo foglio: compilati quando i temi trasversali esistevano già.
PERCORSI_ETICHETTE_COMPLETE = [os.path.join(CARTELLA_ROOT, 'data', 'utils', f'etichette_2026-12_{n}.csv')
                               for n in ('verifica', 'foglio3')]
PERCORSO_POSIZIONI_ONG = os.path.join(CARTELLA_PROCESSED, 'ong_posizioni_permanenti.csv')


def _leggi_etichette() -> pd.DataFrame:
    """Notizie valutate a mano (url -> urgenza, temi): prevalgono sulle regole."""
    parti = [pd.DataFrame(columns=['url', 'urgenza', 'temi', 'con_trasversali'])]
    for percorso, con_trasversali in [(PERCORSO_ETICHETTE, False)] + [(p, True) for p in PERCORSI_ETICHETTE_COMPLETE]:
        if os.path.exists(percorso):
            df = pd.read_csv(percorso, dtype=str, keep_default_na=False, usecols=['url', 'urgenza', 'temi'])
            parti.append(df.assign(con_trasversali=con_trasversali))
    return pd.concat(parti, ignore_index=True)


def _leggi_processed(nome_file: str, scarti: bool = False) -> pd.DataFrame:
    """Un file processato senza i documenti scartati (nlp/rilevanza.py),
    oppure solo quelli se `scarti`. Tutte le sezioni leggono da qui, quindi le
    valutazioni fatte a mano valgono ovunque; i CSV su disco non cambiano."""
    percorso = os.path.join(CARTELLA_PROCESSED, f'{nome_file}.csv')
    if not os.path.exists(percorso):
        return pd.DataFrame()
    df = pd.read_csv(percorso)
    if 'motivo_scarto' not in df.columns or 'url' not in df.columns:
        return pd.DataFrame() if scarti else _applica_correzioni(df)
    df['motivo_scarto'] = df['motivo_scarto'].astype(object)
    et = _leggi_etichette()
    a_mano = (et['urgenza'] == '1') & (et['temi'] == 'NESSUNO')
    # Un voto da 2 in su rimette in vista un documento nascosto; un 1 no.
    df.loc[df['url'].isin(et.loc[et['urgenza'] > '1', 'url']), 'motivo_scarto'] = None
    df.loc[df['url'].isin(et.loc[a_mano, 'url']), 'motivo_scarto'] = 'Scartato a mano'
    return _applica_correzioni(df[df['motivo_scarto'].notna() == scarti].reset_index(drop=True))


def carica_scarti() -> pd.DataFrame:
    """Documenti raccolti ma non mostrati, con il motivo."""
    parti = []
    for nome in [f[0] for f in FONTI_UNIFICATE] + ['feeds_analyzed', 'ong_analyzed']:
        df = _leggi_processed(nome, scarti=True)
        if not df.empty:
            df['fonte'] = df.get('nome_testata', df.get('nome_organizzazione', nome.replace('_analyzed', '')))
            parti.append(df[['data_pubblicazione', 'fonte', 'titolo', 'motivo_scarto', 'url']])
    if not parti:
        return pd.DataFrame(columns=['data_pubblicazione', 'fonte', 'titolo', 'motivo_scarto', 'url'])
    return pd.concat(parti).sort_values('data_pubblicazione', ascending=False).reset_index(drop=True)


# --- LOADER PER FONTE --------------------------------------------------------
def carica_dati_ong() -> pd.DataFrame:
    """ONG analizzate dal NLP (fallback: grezze) + documenti inseriti a mano."""
    df = _leggi_processed('ong_analyzed')
    grezzo = os.path.join(CARTELLA_RAW, 'ong_sample.csv')
    if df.empty and os.path.exists(grezzo):
        df = pd.read_csv(grezzo)
    df_manuali = _applica_correzioni(carica_documenti_manuali())
    return pd.concat([df, df_manuali], ignore_index=True) if not df_manuali.empty else df


def _lista_da_stringa(x):
    if isinstance(x, list):
        return x
    if isinstance(x, str):
        try:
            v = ast.literal_eval(x)
            return v if isinstance(v, list) else []
        except (ValueError, SyntaxError):
            return []
    return []


def carica_dati_garante() -> pd.DataFrame:
    return _leggi_processed('gpdp_analyzed')


def carica_dati_rss_eu() -> pd.DataFrame:
    return _leggi_processed('rss_eu_analyzed')


def carica_dati_tech_news() -> pd.DataFrame:
    return _leggi_processed('tech_news_analyzed')


def carica_dati_eu_parl() -> pd.DataFrame:
    return _leggi_processed('eu_parl_analyzed')


def carica_dati_agcom() -> pd.DataFrame:
    return _leggi_processed('agcom_analyzed')


def carica_dati_gazzetta_ufficiale() -> pd.DataFrame:
    return _leggi_processed('gazzetta_ufficiale_analyzed')


def carica_dati_cjeu() -> pd.DataFrame:
    return _leggi_processed('cjeu_analyzed')


def carica_dati_consultazioni_ue() -> pd.DataFrame:
    return _leggi_processed('consultazioni_ue_analyzed')


def carica_dati_eurlex() -> pd.DataFrame:
    return _leggi_processed('eurlex_analyzed')


def carica_dati_senato() -> pd.DataFrame:
    return _leggi_processed('senato_analyzed')


def carica_dati_feeds() -> pd.DataFrame:
    return _leggi_processed('feeds_analyzed')


def carica_temi() -> dict:
    """Temi attivi del registro -> termini-seme (fallback lessicale per CSV pre-feature)."""
    return carica_temi_registro()


def carica_registro() -> pd.DataFrame:
    """Registro completo dei temi (macro + sotto-temi, tutti gli stati)."""
    return carica_registro_temi()


def carica_topic_emergenti() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Report BERTopic prodotto OFFLINE da nlp/topic_discovery.py: (topic, trend)."""
    df_topic = _leggi_processed('topic_emergenti')
    df_trend = _leggi_processed('topic_emergenti_trend')
    return df_topic, df_trend


# --- VISTA UNIFICATA (Panoramica, Geografia) ---------------------------------
# (file_*_analyzed, etichetta_fonte, tipo_documento, categoria_fonte, canale, colonna_sottofonte)
# REGOLA: ogni scraper registrato deve comparire qui, o i suoi documenti restano
# invisibili nella Panoramica.
FONTI_UNIFICATE: list[tuple[str, str, str, str, str, str | None]] = [
    ('gpdp_analyzed',               'Garante Privacy',    'Provvedimento',  'Ufficiale', 'Garante Privacy',       None),
    ('rss_eu_analyzed',             'Regolatori UE',      'Comunicato',     'Ufficiale', 'Istituzioni UE',        'ente_origine'),
    ('agcom_analyzed',              'AGCOM',              'Documento',      'Ufficiale', 'AGCOM',                 None),
    ('tech_news_analyzed',          'Tech News',          'Articolo',       'Stampa',    'Testate tech',          'nome_testata'),
    ('eu_parl_analyzed',            'Parlamento UE',      'Atto',           'Ufficiale', 'Parlamento UE',         'sotto_fonte'),
    ('gazzetta_ufficiale_analyzed', 'Gazzetta Ufficiale', 'Atto normativo', 'Ufficiale', 'Gazzetta Ufficiale',    'serie'),
    ('cjeu_analyzed',               'CJEU',               'Sentenza',       'Ufficiale', 'Corte di Giustizia UE', None),
    ('consultazioni_ue_analyzed',   'Consultazioni UE',   'Consultazione',  'Ufficiale', 'Consultazioni UE',      None),
    ('eurlex_analyzed',             'EUR-Lex',            'Atto UE',        'Ufficiale', 'EUR-Lex',               None),
    ('senato_analyzed',             'Parlamento italiano', 'Disegno di legge', 'Ufficiale', 'Parlamento italiano', None),
]
# I feed hanno fonti di natura diversa nello stesso file: etichetta e categoria
# si derivano per riga da tipo_fonte/trust_tier. Le ONG usano come fonte il nome
# dell'organizzazione (ground truth del publisher).

COLONNE_UNIFICATE = ['data', 'titolo', 'fonte', 'tipo', 'categoria', 'canale', 'sottofonte', 'url',
                     'ambito_geografico', 'livello_allarme', 'allarme_motivo', 'temi', 'entita', 'testo', 'manuale', 'titolo_originale', 'fatto']

_TIPO_FONTE_A_CATEGORIA = {
    'istituzionale': 'Ufficiale', 'media': 'Stampa',
    'ngo': 'Società civile', 'blog_newsletter': 'Blog/Opinione',
}


def _categoria_feed(row) -> str:
    tf = str(row.get('tipo_fonte', '')).strip().lower()
    if tf in _TIPO_FONTE_A_CATEGORIA:
        return _TIPO_FONTE_A_CATEGORIA[tf]
    try:
        tier = int(float(row.get('trust_tier', 2)))
    except (ValueError, TypeError):
        tier = 2
    return {1: 'Ufficiale', 2: 'Stampa', 3: 'Blog/Opinione'}.get(tier, 'Blog/Opinione')


def _entita(valore) -> list[tuple[str, str]]:
    """'Nome || Categoria || ...' -> [(nome, categoria)] (stringhe-lista del NLP)."""
    out = []
    for e in _lista_da_stringa(valore):
        parti = [p.strip() for p in str(e).split('||')]
        if parti and parti[0]:
            out.append((parti[0], parti[1] if len(parti) > 1 else ''))
    return out


def _pulito(v) -> str:
    s = '' if v is None or (isinstance(v, float) and np.isnan(v)) else str(v).strip()
    return '' if s.lower() == 'nan' else s


def _riga_unificata(row, fonte: str, tipo: str, categoria: str, canale: str, sottofonte: str = '') -> dict:
    return {
        'data': row.get('data_pubblicazione', row.get('Data')),
        'titolo': row.get('titolo', row.get('Titolo', '')),
        'fonte': fonte, 'tipo': tipo, 'categoria': categoria,
        'canale': canale, 'sottofonte': _pulito(sottofonte),
        'url': row.get('url', row.get('Link', '')),
        'ambito_geografico': row.get('Ambito_Geografico', row.get('area_geografica', 'Italia')),
        'livello_allarme': row.get('livello_allarme', 1),
        'allarme_motivo': _pulito(row.get('allarme_motivo', '')),
        'temi': _pulito(row.get('temi_rilevati', '')),
        'entita': _entita(row.get('Entita_Coinvolte')),
        'testo': _pulito(row.get('testo_completo', '')),
        'manuale': _pulito(row.get('fonte', '')) == 'manuale',
        'titolo_originale': _pulito(row.get('titolo_originale', '')),
        'fatto': _pulito(row.get('fatto', '')),
    }


def _completa_temi(a_mano: str, rilevati: str) -> str:
    """Temi scelti a mano, più il tema ampio e i trasversali trovati dal radar,
    se chi ha etichettato non poteva ancora sceglierli."""
    if a_mano in ('', 'NESSUNO'):
        return ''
    extra = [TEMA_GENERALE] + [t for t in rilevati.split('|') if t in TEMI_TRASVERSALI]
    return '|'.join(dict.fromkeys(a_mano.split('|') + extra))


VALUTATO, CORRETTO = 'Valutato a mano', 'Corretto a mano'
AREE = ['Italia', 'Europa', 'USA / Internazionale', 'Asia']


def _applica_correzioni(df: pd.DataFrame) -> pd.DataFrame:
    """I giudizi di una persona prevalgono sulle regole. Prima i fogli di etichette (per
    url), poi le correzioni fatte nella dashboard (per titolo, l'ultima vince), che
    partono da ciò che l'operatore vedeva già."""
    if df.empty or not {'titolo', 'url', 'livello_allarme'} <= set(df.columns):
        return df
    df = df.copy()
    df['livello_allarme'] = pd.to_numeric(df['livello_allarme'], errors='coerce').astype(float)
    for col in ('allarme_motivo', 'temi_rilevati', 'Ambito_Geografico'):
        df[col] = df[col].astype(object) if col in df.columns else None

    et = _leggi_etichette().drop_duplicates('url', keep='last').set_index('url')
    valutati = df['url'].isin(et.index)
    if valutati.any():
        urls = df.loc[valutati, 'url']
        df.loc[valutati, 'livello_allarme'] = pd.to_numeric(urls.map(et['urgenza'])).to_numpy(dtype=float)
        df.loc[valutati, 'allarme_motivo'] = VALUTATO
        df.loc[valutati, 'temi_rilevati'] = [
            _completa_temi(m, '' if t else _pulito(r)) for m, r, t in
            zip(urls.map(et['temi']), df.loc[valutati, 'temi_rilevati'], urls.map(et['con_trasversali']))]

    fb = load_feedback(PERCORSO_FEEDBACK)
    fb = fb[fb['errore_segnalato'].astype(str).str.lower().isin(['true', '1'])]
    titoli = df['titolo'].astype(str).str.strip()
    titoli_fb = fb['titolo'].astype(str).str.strip()

    corretto = pd.to_numeric(fb['livello_allarme_corretto'], errors='coerce').clip(1, 5)
    cambiati = corretto.notna() & (corretto != pd.to_numeric(fb['livello_allarme'], errors='coerce'))
    livelli = titoli.map(dict(zip(titoli_fb[cambiati], corretto[cambiati])))
    df.loc[livelli.notna(), 'livello_allarme'] = livelli[livelli.notna()].astype(float)
    df.loc[livelli.notna(), 'allarme_motivo'] = CORRETTO

    con_area = fb['categoria_corretta'].isin(AREE)
    nuove = titoli.map(dict(zip(titoli_fb[con_area], fb.loc[con_area, 'categoria_corretta'])))
    df.loc[nuove.notna(), 'Ambito_Geografico'] = nuove[nuove.notna()]
    if df['livello_allarme'].notna().all():
        df['livello_allarme'] = df['livello_allarme'].astype(int)
    return df


def correzioni_da_salvare(tabella: pd.DataFrame) -> pd.DataFrame:
    """Le righe toccate nella tabella "Correggi classificazione": basta cambiare urgenza
    o area, senza dover spuntare anche "Segnala errore"."""
    nuovo = pd.to_numeric(tabella['livello_allarme_corretto'], errors='coerce')
    cambiata = nuovo.notna() & (nuovo != pd.to_numeric(tabella['livello_allarme'], errors='coerce'))
    area = tabella['categoria_corretta'].isin(AREE)
    return tabella[cambiata | area | tabella['errore_segnalato'].eq(True)].assign(errore_segnalato=True)


def carica_ricerca() -> pd.DataFrame:
    """Articoli scientifici in tema (nlp/ricerca.py), dal più recente. Restano fuori
    dalla vista unificata: non sono notizie e non hanno un'urgenza."""
    percorso = os.path.join(CARTELLA_PROCESSED, 'ricerca_articoli.csv')
    if not os.path.exists(percorso):
        return pd.DataFrame()
    df = pd.read_csv(percorso, dtype=str, keep_default_na=False)
    df = df[df['motivo_scarto'] == '']
    df = df.assign(ong_collegate=df['ong_collegate'].map(json.loads), temi=df['temi_rilevati'])
    return df.sort_values('data_pubblicazione', ascending=False).reset_index(drop=True)


# Le istituzioni monitorate insieme alle ONG non sono destinatarie di un legame.
ONG_COLLEGABILI = sorted(n for n, p in PROFILI_ONG.items() if p['tipo_organizzazione'] not in NON_ONG
                         and not p['tipo_organizzazione'].startswith('Istituzione'))


def applica_revisioni(df: pd.DataFrame, revisioni: dict[tuple[str, str], str]) -> pd.DataFrame:
    """Un legame per coppia articolo-ONG, con i motivi del radar e lo stato deciso a mano:
    '' (proposta), 'confermato' o 'rimosso'. I rimossi restano, per poterli ripristinare."""
    manuali: dict[str, list[str]] = {}
    for (url, ong), stato in revisioni.items():
        if stato == 'confermato':
            manuali.setdefault(url, []).append(ong)

    def legami(url: str, proposte: list[dict]) -> list[dict]:
        per_ong: dict[str, dict] = {}
        for p in proposte:
            v = per_ong.setdefault(p['ong'], {'ong': p['ong'], 'cita': False, 'affine': None})
            if p['motivo'] == 'cita':
                v['cita'] = True
            else:
                v['affine'] = {k: p[k] for k in ('titolo', 'url', 'tema', 'somiglianza')}
        for ong in manuali.get(url, []):
            per_ong.setdefault(ong, {'ong': ong, 'cita': False, 'affine': None})
        return [{**v, 'stato': revisioni.get((url, o), '')} for o, v in per_ong.items()]

    return df.assign(ong_collegate=[legami(u, c) for u, c in zip(df['url'], df['ong_collegate'])])


def forza_legame(v: dict) -> float:
    """Quanto è sostenuta la proposta del radar: chi ha entrambi i riscontri (nominata e
    affine) viene prima, poi conta la somiglianza. Non dipende dalle revisioni, così la
    mappa non cambia articoli mentre la si corregge."""
    return v['affine']['somiglianza'] + v['cita'] if v['affine'] else 0.0


def scegli_per_mappa(df: pd.DataFrame, n: int, ong=()) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(articoli della mappa, tutti gli altri). Nella mappa gli articoli sono raggruppati
    per ONG principale, per incrociare meno linee."""
    def migliore(legami):
        return max(((forza_legame(v), v['ong']) for v in legami if not ong or v['ong'] in ong), default=(0.0, ''))
    scelte = df['ong_collegate'].map(migliore)
    ordinati = df.assign(_forza=scelte.str[0], _ong=scelte.str[1]).sort_values(
        ['_forza', 'data_pubblicazione'], ascending=False, kind='stable')
    mappa, altri = ordinati.head(n), ordinati.iloc[n:]
    posto = {o: i for i, o in enumerate(mappa['_ong'].drop_duplicates())}
    mappa = mappa.sort_values('_ong', key=lambda s: s.map(posto), kind='stable')
    return mappa.drop(columns=['_forza', '_ong']), altri.drop(columns=['_forza', '_ong'])


def righe_revisione(df: pd.DataFrame, azione: dict) -> list[dict]:
    """Traduce un'azione della mappa in righe del registro; [] se i dati non tornano.
    azione: {url, ong, stato, verso?}; `verso` sposta il legame su un'altra ONG."""
    trovati = df[df['url'] == azione.get('url')]
    coppie = [(azione.get('ong'), azione.get('stato'))]
    if azione.get('verso'):
        coppie = [(azione.get('ong'), 'rimosso'), (azione['verso'], 'confermato')]
    if trovati.empty or any(s not in STATI_LEGAME for _, s in coppie):
        return []
    r = trovati.iloc[0]
    attuali = {v['ong']: v for v in r['ong_collegate']}
    if any(o not in attuali and o not in ONG_COLLEGABILI for o, _ in coppie):
        return []
    return [{'url': r['url'], 'titolo': r['titolo'], 'ong': o, 'stato': s,
             'proposta': motivo_legame(attuali[o]) if o in attuali else ''} for o, s in coppie]


def motivo_legame(v: dict) -> str:
    return ('nominata e affine' if v['cita'] and v['affine'] else 'nominata' if v['cita']
            else 'affine' if v['affine'] else '')


def filtra_ricerca(df: pd.DataFrame, temi=(), ong=(), solo_collegati: bool = True, testo: str = '') -> pd.DataFrame:
    """Filtri della scheda Ricerca; una lista vuota non filtra."""
    nomi = df['ong_collegate'].map(lambda c: {x['ong'] for x in c})
    tieni = pd.Series(True, index=df.index)
    if solo_collegati:
        tieni &= nomi.map(bool)
    if ong:
        tieni &= nomi.map(lambda n: bool(n & set(ong)))
    if temi:
        tieni &= df['temi'].map(lambda t: bool(set(t.split('|')) & set(temi)))
    if testo.strip():
        tieni &= (df['titolo'] + ' ' + df['testo_completo']).str.contains(testo.strip(), case=False, regex=False)
    return df[tieni]


def carica_dati_unificati() -> pd.DataFrame:
    """Tutte le fonti processate in un dataframe standardizzato, con la
    categoria-macro (Ufficiale / Stampa / Blog-Opinione / Società civile) che
    separa i fatti dall'opinione e il canale (scraper) per i raggruppamenti."""
    righe = []
    for nome_file, fonte, tipo, categoria, canale, col_sotto in FONTI_UNIFICATE:
        for _, row in _leggi_processed(nome_file).iterrows():
            sotto = row.get(col_sotto, '') if col_sotto else ''
            righe.append(_riga_unificata(row, fonte, tipo, categoria, canale, sotto))

    for _, row in _leggi_processed('feeds_analyzed').iterrows():
        testata = str(row.get('nome_testata', 'Feed'))
        righe.append(_riga_unificata(row, testata, 'Approfondimento', _categoria_feed(row), 'Feed RSS', testata))

    for _, row in _leggi_processed('ong_analyzed').iterrows():
        nome_ong = str(row.get('nome_organizzazione', 'Organizzazione'))
        righe.append(_riga_unificata(row, nome_ong, 'Comunicato ONG', 'Società civile', 'ONG', nome_ong))

    if not righe:
        return pd.DataFrame(columns=COLONNE_UNIFICATE)
    df = pd.DataFrame(righe)
    df['data'] = pd.to_datetime(df['data'], errors='coerce', format='mixed', utc=True).dt.date
    df['livello_allarme'] = pd.to_numeric(df['livello_allarme'], errors='coerce')
    return df.sort_values('data', ascending=False).reset_index(drop=True)


def prepara_master(df_unificato: pd.DataFrame) -> pd.DataFrame:
    """Vista master: deduplicata per (titolo, fonte, url), più recente prima."""
    df = df_unificato.drop_duplicates(subset=['titolo', 'fonte', 'url'], keep='first').copy()
    df['data'] = pd.to_datetime(df['data'], errors='coerce', format='mixed', utc=True).dt.date
    return _raggruppa_fatti(df.sort_values('data', ascending=False, na_position='last').reset_index(drop=True))


def _raggruppa_fatti(df: pd.DataFrame) -> pd.DataFrame:
    """Per le notizie sullo stesso fatto (nlp/fatti.py): `ordine_fatto`, 0 per quella da
    mostrare per prima, e `altre`, l'elenco delle altre. Precede la più urgente; a parità,
    istituzioni e ONG prima della stampa, poi il testo più lungo."""
    df['ordine_fatto'] = 0
    df['altre'] = [[] for _ in range(len(df))]
    for _, g in df[df['fatto'] != ''].groupby('fatto'):
        g = g.assign(livello=pd.to_numeric(g['livello_allarme'], errors='coerce').fillna(1),
                     diretta=g['categoria'].isin(['Ufficiale', 'Società civile']), lunghezza=g['testo'].str.len())
        g = g.sort_values(['livello', 'diretta', 'lunghezza'], ascending=False, kind='stable')
        voci = g[['titolo', 'url', 'fonte', 'sottofonte', 'livello']].to_dict('records')
        for k, riga in enumerate(g.index):
            df.at[riga, 'ordine_fatto'] = k
            df.at[riga, 'altre'] = voci[:k] + voci[k + 1:]
    return df


# Intervalli della Panoramica. L'export usa INTERVALLO_EXPORT (dati statici).
INTERVALLI_HOME = [("Ultimi 7 giorni", 7), ("Ultimi 14 giorni", 14), ("Ultimi 30 giorni", 30),
                   ("Ultimi 90 giorni", 90), ("Ultimi 180 giorni", 180), ("Tutto lo storico", 9999)]
INTERVALLO_HOME_DEFAULT = 1  # 14 giorni
INTERVALLO_EXPORT = 4        # 180 giorni


def filtra_master(df_master: pd.DataFrame, giorni: int, categorie=None, fonti=None, aree=None,
                  allarme_min: int = 1) -> pd.DataFrame:
    df = df_master
    if giorni != 9999:
        soglia = datetime.now().date() - pd.Timedelta(days=giorni)
        df = df[df['data'] >= soglia]
    mask = df['livello_allarme'].fillna(1) >= allarme_min
    if categorie is not None:
        mask &= df['categoria'].isin(categorie)
    if fonti is not None:
        mask &= df['fonte'].isin(fonti)
    if aree is not None:
        mask &= df['ambito_geografico'].isin(aree)
    return df[mask]


# --- DATI GREZZI PER FONTE -----------------------------------------------------
FONTI_RAW_CSV: dict[str, str] = {
    "Garante Privacy (GPDP)": "gpdp", "AGCOM": "agcom", "ONG e Società Civile": "ong",
    "RSS Regolatori Europei": "rss_eu", "Tech News Italiane": "tech_news",
    "Parlamento Europeo": "eu_parl", "Gazzetta Ufficiale": "gazzetta_ufficiale",
    "CJEU (Corte di Giustizia UE)": "cjeu", "Consultazioni UE": "consultazioni_ue",
    "EUR-Lex": "eurlex", "Parlamento italiano": "senato", "Blog e Newsletter": "feeds",
}


def carica_dati_raw_per_fonte() -> dict:
    """Titolo + data di raccolta dal CSV grezzo di ogni scraper (data/raw/*_sample.csv).
    Non richiede che la pipeline NLP sia già stata eseguita."""
    fonti_raw = {}
    for etichetta, nome_file in FONTI_RAW_CSV.items():
        percorso = os.path.join(CARTELLA_RAW, f'{nome_file}_sample.csv')
        if not os.path.exists(percorso):
            continue
        df = pd.read_csv(percorso)
        if df.empty or 'titolo' not in df.columns or 'data_scraping' not in df.columns:
            continue
        df = df[['titolo', 'data_scraping']].copy()
        df['data_scraping'] = pd.to_datetime(df['data_scraping'], errors='coerce', format='mixed', utc=True)
        df = df.dropna(subset=['data_scraping']).sort_values('data_scraping', ascending=False)
        if not df.empty:
            fonti_raw[etichetta] = df.reset_index(drop=True)
    return fonti_raw


# --- ANALISI TEMPORALE --------------------------------------------------------
def _estrai_data_pubblicazione(df: pd.DataFrame) -> pd.Series:
    for col in ['data_pubblicazione', 'Data', 'publishedAt']:
        if col in df.columns:
            return pd.to_datetime(df[col], errors='coerce', format='mixed', utc=True)
    return pd.Series(pd.NaT, index=df.index)


def carica_dati_per_analisi_temporale() -> pd.DataFrame:
    """Unifica tutti i dataset in un formato standard per l'analisi temporale."""
    fonti_config = [
        (carica_dati_garante(), 'GPDP'), (carica_dati_ong(), 'ONG'),
        (carica_dati_rss_eu(), 'EU RSS'), (carica_dati_tech_news(), 'Tech News'),
        (carica_dati_eu_parl(), 'Parlamento EU'), (carica_dati_agcom(), 'AGCOM'),
        (carica_dati_gazzetta_ufficiale(), 'Gazzetta Ufficiale'), (carica_dati_cjeu(), 'CJEU'),
        (carica_dati_consultazioni_ue(), 'Consultazioni UE'), (carica_dati_eurlex(), 'EUR-Lex'),
        (carica_dati_senato(), 'Parlamento italiano'),
        (carica_dati_feeds(), 'Blog/Newsletter'),
    ]
    blocchi = []
    for df_src, etichetta in fonti_config:
        if df_src.empty:
            continue
        blocco = pd.DataFrame()
        blocco['data'] = _estrai_data_pubblicazione(df_src)
        blocco['fonte'] = etichetta
        t_tit = df_src['titolo'].fillna('').astype(str) if 'titolo' in df_src.columns else pd.Series([''] * len(df_src))
        t_txt = df_src['testo_completo'].fillna('').astype(str) if 'testo_completo' in df_src.columns else pd.Series([''] * len(df_src))
        blocco['testo_ricerca'] = [f"{a} {b}".lower() for a, b in zip(t_tit.values, t_txt.values)]
        # Temi già rilevati dal NLP (persistiti); fallback lessicale solo per CSV pre-feature.
        if 'temi_rilevati' in df_src.columns:
            blocco['temi_rilevati'] = df_src['temi_rilevati'].fillna('').astype(str).values
        else:
            temi_fb = carica_temi()
            blocco['temi_rilevati'] = ['|'.join(t for t, termini in temi_fb.items() if any(x in ts for x in termini))
                                       for ts in blocco['testo_ricerca']]
        blocco['importo_eur'] = (pd.to_numeric(df_src['importo_eur'], errors='coerce')
                                 if 'importo_eur' in df_src.columns else float('nan'))
        blocchi.append(blocco)

    if not blocchi:
        return pd.DataFrame(columns=['data', 'fonte', 'temi_rilevati', 'importo_eur'])
    df = pd.concat(blocchi, ignore_index=True)
    df['data'] = pd.to_datetime(df['data'], errors='coerce', format='mixed', utc=True)
    return df.dropna(subset=['data'])


INTERVALLI_TEMPO = [("Ultimi 6 mesi", 180), ("Ultimo anno", 365), ("Tutto lo storico", 0)]
LIVELLI_TEMI = ["Macro-temi", "Sotto-temi", "Tutti"]


def filtra_periodo(df_temporale: pd.DataFrame, giorni: int) -> pd.DataFrame:
    if giorni <= 0:
        return df_temporale.copy()
    soglia = pd.Timestamp.now(tz='UTC') - pd.Timedelta(days=giorni)
    return df_temporale[df_temporale['data'] >= soglia].copy()


def _mese(serie_dt: pd.Series) -> pd.Series:
    return serie_dt.dt.tz_convert(None).dt.to_period('M').astype(str)


def conteggio_mensile_per_fonte(df: pd.DataFrame) -> pd.DataFrame:
    return (df.groupby([_mese(df['data']).rename('mese'), 'fonte']).size()
            .reset_index(name='conteggio').sort_values('mese'))


def sanzioni_mensili(df: pd.DataFrame) -> pd.DataFrame:
    if 'importo_eur' not in df.columns:
        return pd.DataFrame()
    s = df[pd.to_numeric(df['importo_eur'], errors='coerce') > 0]
    if s.empty:
        return pd.DataFrame()
    return (s.groupby(_mese(s['data']).rename('mese'))['importo_eur'].sum()
            .reset_index().sort_values('mese'))


def temi_ammessi(livello: str, registro: pd.DataFrame):
    attivi = registro[registro['stato'] == 'attivo']
    if livello == "Macro-temi":
        return set(attivi[attivi['padre'] == '']['tema'])
    if livello == "Sotto-temi":
        return set(attivi[attivi['padre'] != '']['tema'])
    return None


def conteggio_temi_mensile(df: pd.DataFrame, ammessi) -> pd.DataFrame:
    """mese x tema dai temi persistiti dal NLP (nessun ricalcolo a runtime)."""
    if df.empty:
        return pd.DataFrame(columns=['mese', 'tema', 'conteggio'])
    mesi = _mese(df['data']).values
    righe = []
    for mese, temi in zip(mesi, df['temi_rilevati'].fillna('').astype(str).values):
        for tema in temi.split('|'):
            if tema and (ammessi is None or tema in ammessi):
                righe.append((mese, tema))
    if not righe:
        return pd.DataFrame(columns=['mese', 'tema', 'conteggio'])
    return (pd.DataFrame(righe, columns=['mese', 'tema']).groupby(['mese', 'tema']).size()
            .reset_index(name='conteggio').sort_values('mese'))


def confronto_temi(df_kw: pd.DataFrame):
    """Variazione % della frequenza media: ultimi 2 mesi vs 2 precedenti.
    Ritorna (confronto, mesi_precedenti, mesi_recenti) o None se < 4 mesi."""
    mesi = sorted(df_kw['mese'].unique())
    if len(mesi) < 4:
        return None
    recenti, precedenti = mesi[-2:], mesi[-4:-2]

    def media(sel):
        return df_kw[df_kw['mese'].isin(sel)].groupby('tema')['conteggio'].mean()

    c = pd.DataFrame({'freq_recente': media(recenti), 'freq_precedente': media(precedenti)}).fillna(0)
    c['variazione_pct'] = ((c['freq_recente'] - c['freq_precedente'])
                           / c['freq_precedente'].replace(0, float('nan')) * 100).round(1)
    c = c.dropna(subset=['variazione_pct']).sort_values('variazione_pct', ascending=False)
    return c, precedenti, recenti


# --- MAPPA DI POSIZIONAMENTO --------------------------------------------------
_AMBITO_SCORE = {'Italia': -0.65, 'Europa': 0.15, 'USA / Internazionale': 0.75, 'Asia': 0.55}
_AREA_ONG_SCORE = {'italia': -0.5, 'europa': 0.1, 'unione europea': 0.1,
                   'internazionale': 0.6, 'mondiale': 0.7}
_KW_LEGALE = (
    "legge", "normativa", "provvedimento", "multa", "sentenza", "regolamento",
    "tribunale", "avvocato", "giurisprudenza", "ricorso", "decreto", "sanzione",
    "violazione", "illecito", "procedimento", "delibera", "autorità", "gdpr",
    "direttiva", "codice privacy", "corte", "giudice", "contenziosi",
    "regulation", "enforcement", "fine", "court", "compliance",
    "lawsuit", "ruling", "judgment", "penalty", "legislation",
    "infringement", "supervisory authority", "legal action", "appeal",
    "complaint", "sanction", "legal challenge", "gdpr article",
    "data protection authority", "dpa decision",
)
_KW_TECNICO = (
    "algoritmo", "crittografia", "software", "hardware",
    "intelligenza artificiale", "machine learning", "dataset",
    "biometri", "cybersecurity", "exploit", "vulnerabilit", "hacker",
    "cifratura", "open source", "api", "rete neurale", "llm", "deepfake",
    "algorithm", "encryption", "neural network", "biometric",
    "vulnerability", "open source software", "artificial intelligence",
    "surveillance technology", "fingerprinting", "large language model",
    "deepfake", "adversarial", "model training", "training data",
    "technical standard", "interoperability",
)
# Baseline Y dal focus dichiarato nel profilo ONG (negativo = tecnico, positivo = legale).
_BASELINE_Y_ONG = {
    "Hermes Center": -0.50, "AI Forensics": -0.45, "AlgorithmWatch": -0.40,
    "Electronic Frontier Foundation": -0.25, "Slow Web": -0.20, "NINA": -0.20,
    "Privacy International": -0.15, "Access Now": -0.15, "Privacy Network": -0.05,
    "Open Rights Group": 0.00, "EDRi (Europa)": 0.15, "Consiglio d'Europa": 0.25,
    "The Good Lobby Italia": 0.20, "Amnesty Italia": 0.20, "Antigone": 0.25,
    "SOMO (Multinazionali)": 0.15, "Italiani Senza Cittadinanza": 0.15, "STRALI": 0.10,
    "EDPS Garante Privacy UE": 0.30, "Commissione Europea DG Connect": 0.35,
    "AI Act Monitor": 0.40, "Noyb (Privacy UE)": 0.50,
}


def _calcola_scores(row) -> pd.Series:
    # Asse X: geografia, sfumata con la baseline del profilo ONG
    score_geo = _AMBITO_SCORE.get(str(row.get('Ambito_Geografico', '')).strip(), 0.0)
    area_ong = str(row.get('area_geografica', '')).lower()
    for k, v in _AREA_ONG_SCORE.items():
        if k in area_ong:
            score_geo = round((score_geo + v) / 2, 3)
            break
    # Asse Y: 60% baseline da profilo ONG, 40% segnale testuale bilingue
    baseline_y = _BASELINE_Y_ONG.get(str(row.get('nome_organizzazione', '')), 0.0)
    testo = ' '.join(filter(None, [str(row.get('titolo', '')),
                                   str(row.get('testo_completo', ''))[:1500]])).lower()
    punti = sum(0.1 for p in _KW_LEGALE if p in testo) - sum(0.1 for p in _KW_TECNICO if p in testo)
    text_signal = max(-1.0, min(1.0, punti))
    score_tl = round(max(-1.0, min(1.0, 0.6 * baseline_y + 0.4 * text_signal)), 3)
    return pd.Series([score_tl, score_geo])


def prepara_posizionamento(df_ong: pd.DataFrame, salva: bool = False) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(notizie, centroidi ONG) per la mappa. Le posizioni ONG sono persistite in
    ong_posizioni_permanenti.csv e aggiornate solo per le ONG con dati nuovi, così
    una ONG non torna al centro quando le sue notizie escono dalla finestra.
    Con salva=False (export) il file viene solo letto."""
    df_notizie = df_ong.copy()
    df_notizie[['score_tech_legale', 'score_geografia']] = df_notizie.apply(_calcola_scores, axis=1)

    nuovi = df_notizie.groupby('nome_organizzazione').agg(
        score_tech_legale=('score_tech_legale', 'mean'),
        score_geografia=('score_geografia', 'mean'),
        numero_articoli=('titolo', 'count')).reset_index().rename(columns={'nome_organizzazione': 'nome'})

    if os.path.exists(PERCORSO_POSIZIONI_ONG):
        salvati = pd.read_csv(PERCORSO_POSIZIONI_ONG)
        for _, r in nuovi.iterrows():
            if r['nome'] in salvati['nome'].values:
                i = salvati.index[salvati['nome'] == r['nome']][0]
                for c in ('score_tech_legale', 'score_geografia', 'numero_articoli'):
                    salvati.at[i, c] = r[c]
            else:
                salvati = pd.concat([salvati, pd.DataFrame([r])], ignore_index=True)
        centroidi = salvati
    else:
        centroidi = nuovi
    if salva:
        centroidi.to_csv(PERCORSO_POSIZIONI_ONG, index=False)

    # Le ONG del profilo mai viste restano al centro (nessun dato)
    mancanti = [n for n in PROFILI_ONG if n not in set(centroidi['nome'])]
    if mancanti:
        centroidi = pd.concat([centroidi, pd.DataFrame(
            [{'nome': n, 'score_tech_legale': 0, 'score_geografia': 0, 'numero_articoli': 0} for n in mancanti])],
            ignore_index=True)
    return df_notizie, centroidi


# --- NETWORK ONG <-> TEMI -----------------------------------------------------
STOPWORDS_MATCHING = {
    "del", "della", "dei", "delle", "dello", "degli", "per", "con", "che", "una", "uno",
    "gli", "nella", "nel", "nello", "sul", "sulla", "sui", "come", "loro", "questo",
    "questa", "sono", "essere", "anche", "alla", "alle", "agli", "and", "the", "of", "for",
}


def _parole_significative(testo) -> set:
    """Parole >3 caratteri, minuscole, senza stopword (matching keyword-overlap)."""
    if not testo:
        return set()
    parole = set()
    for token in str(testo).lower().replace(',', ' ').replace(';', ' ').split():
        token = token.strip('.,;:()[]"\'')
        if len(token) > 3 and token not in STOPWORDS_MATCHING:
            parole.add(token)
    return parole


def _termini_da_lista_serializzata(valore) -> set:
    termini = set()
    for frase in _lista_da_stringa(valore):
        termini |= _parole_significative(frase)
    return termini


_SINONIMI_TEMA = {
    'intelligenza artificiale': 'Intelligenza Artificiale', 'ia': 'Intelligenza Artificiale',
    'ai': 'Intelligenza Artificiale', 'artificial intelligence': 'Intelligenza Artificiale',
    'crittografia': 'Crittografia', 'criptografia': 'Crittografia',
}


def _normalizza_tema(tema: str) -> str:
    low = tema.strip().lower()
    for sin, standard in _SINONIMI_TEMA.items():
        if sin in low or low == sin:
            return standard
    return tema.strip().title()


def correzioni_ong_manuali() -> dict:
    """titolo -> ONG corretta (tipo_correzione 'ong_collegata'); l'ultima vince."""
    df = load_feedback(PERCORSO_FEEDBACK)
    out: dict = {}
    if df.empty:
        return out
    for _, r in df[df['tipo_correzione'] == 'ong_collegata'].iterrows():
        t, o = str(r.get('titolo', '')).strip(), str(r.get('ong_collegata_corretta', '')).strip()
        if t and o:
            out[t] = o
    return out


GRUPPI_GRAFO = {
    'ONG': ('#1f4fd8', 'ONG'),
    'Tema': ('#0c1c2e', 'Temi'),
    'Notizia': ('#2a9d8f', 'Notizie pubblicate dalle ONG'),
    'NotiziaGenerale': ('#d08a1d', 'Notizie da altre fonti'),
}


# Finestra delle notizie nella rete: quelle con urgenza 4-5 restano più a lungo.
GIORNI_RETE, GIORNI_RETE_URGENTI = 30, 180


def _in_finestra(df: pd.DataFrame, giorni: int, giorni_urgenti: int) -> pd.Series:
    oggi = pd.Timestamp(datetime.now().date())
    date = pd.to_datetime(df['data_pubblicazione'], errors='coerce')
    urgenti = df['livello_allarme'] >= SOGLIA_IMPORTANTE
    return (date >= oggi - pd.Timedelta(days=giorni)) | (urgenti & (date >= oggi - pd.Timedelta(days=giorni_urgenti)))


def costruisci_grafo(df_ong: pd.DataFrame, fonti_generaliste: dict[str, pd.DataFrame],
                     profilo_keywords: dict, correzioni: dict,
                     giorni: int = GIORNI_RETE, giorni_urgenti: int = GIORNI_RETE_URGENTI):
    """Grafo ONG -> Temi -> Notizie (le recenti, più quelle urgenti fino a un limite
    più lungo; senza data restano fuori). Notizie ONG agganciate al publisher (ground
    truth), con override delle correzioni manuali; notizie di altre fonti agganciate
    al tema con più overlap lessicale (nessun aggancio forzato sotto soglia)."""
    import networkx as nx
    from nlp.entity_linking import link_ong

    G = nx.Graph()
    tema_keywords: dict = {}
    for nome_ong, dati_ong in PROFILI_ONG.items():
        G.add_node(nome_ong, group='ONG', testo=dati_ong['descrizione'])
        for tema in dati_ong.get('focus', []):
            tn = _normalizza_tema(tema)
            if tn not in G:
                G.add_node(tn, group='Tema')
            G.add_edge(nome_ong, tn)
            tema_keywords.setdefault(tn, set())
            tema_keywords[tn] |= _parole_significative(tema) | _parole_significative(tn)

    profili_arricchiti = {n: {**d, 'focus': list(d.get('focus', [])) + profilo_keywords.get(n, [])}
                          for n, d in PROFILI_ONG.items()}

    df = df_ong.copy()
    df['data_pubblicazione'] = pd.to_datetime(df['data_pubblicazione'], errors='coerce',
                                              format='mixed', utc=True).dt.date
    df['livello_allarme'] = pd.to_numeric(df['livello_allarme'], errors='coerce').fillna(1)
    for _, n in df[_in_finestra(df, giorni, giorni_urgenti)].iterrows():
        titolo = str(n['titolo'])
        ancora = correzioni.get(str(n['titolo']).strip())
        ancora = ancora if ancora in G else None
        if ancora is None:
            pub = str(n.get('nome_organizzazione', '')).strip()
            ancora = pub if pub in G else None
        if ancora is None:
            testo = (str(n['titolo']) + " " + str(n.get('testo_completo', ''))).lower()
            cand, _ = link_ong(testo, profili_arricchiti, return_score=True)
            ancora = cand if cand in G else None
        if ancora is not None:
            chiave = f'notizia:{titolo}'
            if chiave not in G:
                G.add_node(chiave, group='Notizia', titolo=titolo, url=str(n.get('url', '')),
                           data=n['data_pubblicazione'], fonte=str(n.get('nome_organizzazione', '')))
                G.add_edge(ancora, chiave)

    for etichetta, df_f in fonti_generaliste.items():
        if df_f.empty or 'titolo' not in df_f.columns:
            continue
        df_f = df_f.copy()
        df_f['data_pubblicazione'] = pd.to_datetime(df_f.get('data_pubblicazione'), errors='coerce',
                                                    format='mixed', utc=True).dt.date
        df_f['livello_allarme'] = pd.to_numeric(df_f.get('livello_allarme', 1), errors='coerce').fillna(1)
        for _, n in df_f[_in_finestra(df_f, giorni, giorni_urgenti)].iterrows():
            titolo_raw = str(n.get('titolo', '')).strip()
            if not titolo_raw:
                continue
            termini = (_parole_significative(n.get('titolo', ''))
                       | _termini_da_lista_serializzata(n.get('Parole_Chiave'))
                       | _termini_da_lista_serializzata(n.get('Entita_Coinvolte')))
            migliore, punteggio = None, 0
            for tn, parole in tema_keywords.items():
                s = len(termini & parole)
                if s > punteggio:
                    migliore, punteggio = tn, s
            if migliore is None or punteggio < 1:
                continue
            chiave = f'generale:{titolo_raw}'
            if chiave not in G:
                G.add_node(chiave, group='NotiziaGenerale', titolo=titolo_raw, url=str(n.get('url', '')),
                           data=n['data_pubblicazione'], fonte=etichetta)
                G.add_edge(migliore, chiave)
    return G


def statistiche_grafo(G) -> dict:
    gruppi = [d.get('group') for _, d in G.nodes(data=True)]
    return {'ONG': gruppi.count('ONG'), 'Tema': gruppi.count('Tema'),
            'Notizia': gruppi.count('Notizia'), 'NotiziaGenerale': gruppi.count('NotiziaGenerale'),
            'archi': G.number_of_edges()}


def data_aggiornamento() -> datetime | None:
    """Ultima modifica dei CSV processati: la 'data dei dati' mostrata nel masthead."""
    import glob
    file = glob.glob(os.path.join(CARTELLA_PROCESSED, '*_analyzed.csv'))
    return datetime.fromtimestamp(max(os.path.getmtime(f) for f in file)) if file else None


def ong_come_unificato(df_ong: pd.DataFrame, df_master: pd.DataFrame) -> pd.DataFrame:
    """Documenti ONG (compresi quelli inseriti a mano) nel formato della vista
    unificata, per le schede documento della scheda Campagne ONG. Le altre notizie
    sullo stesso fatto si prendono da df_master, che comprende tutte le fonti."""
    if df_ong.empty:
        return pd.DataFrame(columns=COLONNE_UNIFICATE)
    righe = [_riga_unificata(r, str(r.get('nome_organizzazione', 'Organizzazione')), 'Comunicato ONG',
                             'Società civile', 'ONG', str(r.get('nome_organizzazione', '')))
             for _, r in df_ong.iterrows()]
    df = pd.DataFrame(righe)
    df['data'] = pd.to_datetime(df['data'], errors='coerce', format='mixed', utc=True).dt.date
    if df_master.empty:
        return _raggruppa_fatti(df)
    gruppi = df_master[df_master['fatto'] != ''].drop_duplicates('url').set_index('url')
    df['ordine_fatto'] = df['url'].map(gruppi['ordine_fatto']).fillna(0).astype(int)
    df['altre'] = [a if isinstance(a, list) else [] for a in df['url'].map(gruppi['altre'])]
    return df
