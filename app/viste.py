"""
Contenuto delle schede descritto come blocchi neutri rispetto al target.

Ogni scheda è una lista di blocchi (HTML, grafico, pannello, colonne, dettagli,
tabella, mappa, selettore). La dashboard li rende con i widget Streamlit,
app/export_html.py con HTML statico: lo stesso contenuto, nello stesso ordine,
con lo stesso aspetto. I widget interattivi (filtri, strumenti di correzione)
restano nella dashboard; l'export mostra lo stato dei filtri predefiniti.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

import pandas as pd

try:
    from . import dati, tema, grafici
    from .tema import esc, fmt_int
except ImportError:
    import dati
    import tema
    import grafici
    from tema import esc, fmt_int

from nlp.allarme import SOGLIA_IMPORTANTE  # noqa: E402


# --- BLOCCHI -----------------------------------------------------------------
@dataclass
class Html:
    html: str


@dataclass
class Grafico:
    fig: object


@dataclass
class Pannello:
    titolo: str
    blocchi: list
    sottotitolo: str = ''
    nota: str = ''


@dataclass
class Colonne:
    colonne: list
    pesi: list = field(default_factory=list)


@dataclass
class Dettagli:
    titolo: str
    blocchi: list
    aperto: bool = False


@dataclass
class Tabella:
    df: pd.DataFrame
    formati: dict = field(default_factory=dict)
    etichette: dict = field(default_factory=dict)


@dataclass
class MappaRadar:
    """Mappa navigabile (app/mappa_radar.js): la stessa in dashboard e nell'export."""
    dati: dict
    chiave: str


@dataclass
class MappaRicerca:
    """Mappa ONG-articoli (app/mappa_ricerca.js): modificabile in dashboard, sola lettura nell'export."""
    dati: dict


@dataclass
class Selettore:
    """Scelta di un gruppo fra molti: st.selectbox in dashboard, <select> nell'export."""
    etichetta: str
    opzioni: dict  # etichetta opzione -> lista di blocchi
    chiave: str = 'selettore'


def filtri_attivi(voci: list[tuple[str, str]]) -> Pannello:
    """Riepilogo dei filtri (solo export: in dashboard al suo posto ci sono i widget)."""
    pills = ''.join(f'<span class="pill">{esc(k)}: <strong>{esc(v)}</strong></span>' for k, v in voci)
    return Pannello('Filtri', [Html(tema.rd(f'<div class="doc-tags">{pills}</div>'))],
                    nota='Valori fissi: in questa pagina i filtri non si cambiano.')


# --- HOMEPAGE ----------------------------------------------------------------
def testata_inizio(df_master: pd.DataFrame, stamp: str) -> Html:
    ultimi7 = int((df_master['data'] >= (datetime.now().date() - pd.Timedelta(days=7))).sum())
    alto = int((df_master['livello_allarme'] >= SOGLIA_IMPORTANTE).sum())
    date = pd.to_datetime(df_master['data'], errors='coerce').dropna()
    periodo = f"{date.min():%d/%m/%Y} – {date.max():%d/%m/%Y}" if not date.empty else 'n.d.'
    kpis = [(fmt_int(len(df_master)), 'documenti analizzati'),
            (fmt_int(df_master['fonte'].nunique()), 'fonti monitorate'),
            (fmt_int(alto), 'con urgenza 4 o 5', 'alto'),
            (fmt_int(ultimi7), 'pubblicati negli ultimi 7 giorni'),
            (periodo, 'periodo coperto', 'small')]
    return Html(tema.rd(tema.hero('Radar Diritti', 'Digitali', tema.LEDE, stamp) + tema.kpi_row(kpis)))


# --- CERCA (solo dashboard) ------------------------------------------------------
def testata_cerca() -> Html:
    return Html(tema.rd(tema.sec_head(
        'Cerca nelle notizie',
        'Cerca nel titolo e nel testo di tutte le notizie, di qualsiasi data e urgenza. Più parole devono esserci '
        'tutte; tra virgolette vale la frase esatta.')))


def vista_cerca(trovate: pd.DataFrame, mostrate: int, scartate: pd.DataFrame, senza_filtri: int = 0) -> list:
    nel_titolo = int(trovate['nel_titolo'].sum())
    if trovate.empty:
        consiglio = (f'Togliendo i filtri ne trovi {fmt_int(senza_filtri)}.' if senza_filtri
                     else 'Prova con meno parole o con il termine inglese.')
        blocchi = [Html(tema.rd(tema.callout(f'Nessuna notizia trovata. {consiglio}')))]
    else:
        conta = '1 notizia trovata' if len(trovate) == 1 else f'{fmt_int(len(trovate))} notizie trovate'
        blocchi = [Html(tema.rd(
            tema.sottotitolo(conta)
            + tema.nota((f'{fmt_int(nel_titolo)} con le parole nel titolo, mostrate per prime. ' if nel_titolo else '')
                        + 'Ordine: dalla più recente.')
            + tema.doc_cards(trovate, mostrate)))]
    if not scartate.empty:
        blocchi.append(Dettagli(f'Tra i documenti scartati ({fmt_int(len(scartate))})', [
            Html(tema.rd(tema.nota('Il radar li ha esclusi. Qui si cerca solo nel titolo.'))),
            Tabella(scartate[['data', 'fonte', 'titolo', 'motivo_scarto', 'url']],
                    formati={'data': 'data', 'url': 'link'},
                    etichette={'data': 'Data', 'fonte': 'Fonte', 'titolo': 'Titolo', 'motivo_scarto': 'Motivo',
                               'url': 'Link'})]))
    return blocchi


# --- 1. PANORAMICA -------------------------------------------------------------
def testata_home() -> Html:
    return Html(tema.rd(tema.sec_head(
        'Panoramica',
        'Volume dei documenti raccolti nel tempo e ultime uscite, da tutte le fonti processate. '
        'In rosso i documenti con urgenza 4 o 5.')))


def vista_home(df: pd.DataFrame, dati_raw: dict | None) -> list:
    """dati_raw=None: senza l'elenco grezzo per fonte (sito pubblico)."""
    senza_data = int(df['data'].isna().sum())
    if df.dropna(subset=['data']).empty:
        timeline = [Html(tema.rd(tema.vuoto('Nessun documento datato con i filtri correnti.')))]
    else:
        timeline = [Grafico(grafici.timeline_giornaliera(df))]
    per_canale = df['canale'].value_counts()
    blocchi = [
        Colonne([
            [Pannello('Eventi per giorno', timeline,
                      sottotitolo=f'{fmt_int(len(df))} documenti nella vista',
                      nota=(f'{fmt_int(senza_data)} documenti senza data di pubblicazione non compaiono nel grafico.'
                            if senza_data else ''))],
            [Pannello('Documenti per canale', [Html(tema.rd(tema.hbars(per_canale)))],
                      sottotitolo='Canale di raccolta (scraper)')],
        ], pesi=[1.35, 1]),
        Html(tema.rd(tema.sottotitolo('Ultimi 12 eventi') + tema.doc_cards(df, 12, raggruppa=True))),
        Dettagli('Tabella · ultimi 50 eventi', [Tabella(
            df[['data', 'categoria', 'fonte', 'tipo', 'titolo', 'livello_allarme']].head(50),
            formati={'data': 'data'},
            etichette={'data': 'Data', 'categoria': 'Categoria', 'fonte': 'Fonte', 'tipo': 'Tipo',
                       'titolo': 'Titolo', 'livello_allarme': 'Urgenza'})]),
    ]
    if dati_raw:
        blocchi.append(Pannello(
            'Ultime notizie per fonte',
            [Dettagli(f'{etichetta} — {fmt_int(len(d))} notizie', [Tabella(
                d, formati={'data_scraping': 'dataora'},
                etichette={'titolo': 'Titolo', 'data_scraping': 'Data raccolta'})])
             for etichetta, d in dati_raw.items()],
            sottotitolo='Titolo e data di raccolta dal CSV grezzo di ciascuno scraper, '
                        'indipendentemente dalla classificazione NLP.'))
    elif dati_raw is not None:
        blocchi.append(Html(tema.rd(tema.callout(
            'Nessun dato grezzo trovato in <code>data/raw/</code>. Esegui gli scraper per popolare questa sezione.'))))
    return blocchi


# --- SI PUÒ ANCORA INTERVENIRE -----------------------------------------------------
GIORNI_SENZA_VERIFICA = 2


def testata_consultazioni() -> Html:
    return Html(tema.rd(tema.sec_head(
        'Si può ancora intervenire',
        'Consultazioni della Commissione europea aperte a cittadini e associazioni, dalla scadenza più vicina. '
        'Compaiono tutte quelle in tema, qualunque sia la loro urgenza. Per ora manca il livello italiano.')))


def _schede_consultazioni(df: pd.DataFrame, oggi) -> str:
    return '<div class="docs">' + ''.join(tema.scheda_consultazione(r, oggi) for r in df.to_dict('records')) + '</div>'


def vista_consultazioni(aperte: pd.DataFrame, chiuse: pd.DataFrame, altre: pd.DataFrame, verifica, oggi,
                        statico: bool = False) -> list:
    if verifica is None:
        blocchi = [Html(tema.rd(tema.callout(
            "Il portale della Commissione non è ancora stato letto: l'elenco può essere incompleto.", 'warn')))]
    elif (oggi - verifica).days > GIORNI_SENZA_VERIFICA:
        blocchi = [Html(tema.rd(tema.callout(
            f'Ultima verifica sul portale: {verifica:%d/%m/%Y}. Proroghe e chiusure successive non sono visibili: '
            'controlla la pagina ufficiale.', 'warn')))]
    else:
        blocchi = [Html(tema.rd(tema.nota(f'Ultima verifica sul portale: {verifica:%d/%m/%Y}.')))]

    giorni = aperte['scadenza'].map(lambda d: (d - oggi).days).astype(int)
    gruppi = ([(f'Aperte al {oggi:%d/%m/%Y}', aperte)] if statico else
              [('Entro 7 giorni', aperte[giorni <= 7]), ('Entro 30 giorni', aperte[(giorni > 7) & (giorni <= 30)]),
               ('Più avanti', aperte[giorni > 30])])
    for titolo, df in gruppi:
        if not df.empty:
            blocchi.append(Html(tema.rd(tema.sottotitolo(f'{titolo} ({len(df)})')
                                        + _schede_consultazioni(df, None if statico else oggi))))
    if aperte.empty:
        blocchi.append(Html(tema.rd(tema.callout('Nessuna consultazione in tema aperta in questo momento.'))))
    if not chiuse.empty:
        blocchi.append(Dettagli(f'Chiuse negli ultimi 30 giorni ({len(chiuse)})', [Tabella(
            chiuse[['chiusa', 'titolo', 'stato', 'nota', 'url']], formati={'chiusa': 'data', 'url': 'link'},
            etichette={'chiusa': 'Chiusa il', 'titolo': 'Titolo', 'stato': 'Stato', 'nota': 'Nota', 'url': 'Link'})]))
    if not altre.empty:
        blocchi.append(Dettagli(f'Altre consultazioni aperte, fuori dai temi del radar ({len(altre)})', [
            Html(tema.rd(tema.nota('Il radar le ha escluse in base alle parole del titolo e del riassunto. '
                                   "L'elenco è qui perché il filtro può sbagliare."))),
            Tabella(altre[['scadenza', 'titolo', 'url']], formati={'scadenza': 'data', 'url': 'link'},
                    etichette={'scadenza': 'Scade il', 'titolo': 'Titolo', 'url': 'Link'})]))
    return blocchi


def vista_prossime(aperte: pd.DataFrame, oggi) -> list:
    """Homepage: le tre scadenze più vicine."""
    if aperte.empty:
        return []
    return [Html(tema.rd(tema.sottotitolo('Si può ancora intervenire') + _schede_consultazioni(aperte.head(3), oggi)))]


# --- SEGNALI -----------------------------------------------------------------------
SEGNALI_PER_PERSONA = 3


def testata_segnali() -> Html:
    return Html(tema.rd(tema.sec_head(
        'Segnali',
        'Cosa scrivono poche persone che possono arrivare prima delle notizie. Servono a sapere dove guardare, '
        'non a dimostrare qualcosa; il conteggio accanto a ogni nome dice se succede davvero.')
        + tema.callout("Contenuti <strong>non verificati</strong>: sono opinioni e anticipazioni di chi scrive, non del radar. "
                       "Non hanno un'urgenza e non contano in mappe, andamenti e ricerca.", 'warn')))


def _riepilogo_segnali(df: pd.DataFrame) -> str:
    if df.empty:
        return 'Ancora nessun segnale raccolto.'
    collegati = [n[0]['giorni'] for n in df['notizie'] if n]
    anticipi = sorted(g for g in collegati if g > 0)
    testo = (f'Segnali in tema raccolti: {fmt_int(len(df))}, dal {df["data"].dropna().min():%d/%m/%Y}. '
             + (f'Collegati a una notizia: {len(collegati)}, di cui in anticipo {len(anticipi)}' if collegati
                else 'Nessuno collegato finora a una notizia'))
    return testo + (f' (in media di {sum(anticipi) / len(anticipi):.0f} giorni).' if anticipi else '.')


def vista_segnali(df: pd.DataFrame, persone: pd.DataFrame, oggi) -> list:
    recenti = df[df['data'].map(lambda d: pd.notna(d) and (oggi - d).days <= dati.GIORNI_SEGNALI).astype(bool)]
    blocchi, altri = [], []
    for p in persone.to_dict('records'):
        suoi = recenti[recenti['persona'] == p['nome']]
        altri.append(suoi.iloc[SEGNALI_PER_PERSONA:])
        schede = ''.join(tema.scheda_segnale(r) for r in suoi.head(SEGNALI_PER_PERSONA).to_dict('records'))
        blocchi.append(Html(tema.rd(
            tema.testata_persona(p, _riepilogo_segnali(df[df['persona'] == p['nome']]))
            + (f'<div class="docs">{schede}</div>' if schede
               else tema.vuoto(f'Nessun segnale in tema negli ultimi {dati.GIORNI_SEGNALI} giorni.')))))
    resto = pd.concat(altri) if altri else pd.DataFrame()
    if not resto.empty:
        blocchi.append(Dettagli(f'Altri segnali degli ultimi {dati.GIORNI_SEGNALI} giorni ({len(resto)})', [Tabella(
            resto.sort_values('quando', ascending=False)[['data', 'persona', 'titolo', 'url']],
            formati={'data': 'data', 'url': 'link'},
            etichette={'data': 'Data', 'persona': 'Chi', 'titolo': 'Testo in italiano (tradotto se serve)', 'url': 'Link'})]))
    return blocchi


# --- 2. CAMPAGNE ONG -----------------------------------------------------------
def testata_ong() -> Html:
    return Html(tema.rd(tema.sec_head(
        'Campagne ONG',
        'Comunicati, report e prese di posizione delle organizzazioni della società civile monitorate.')))


def avviso_ong_mancanti(mancanti: list[str]) -> list:
    if not mancanti:
        return []
    return [Html(tema.rd(tema.callout(
        f'{len(mancanti)} ONG senza documenti raccolti: ' + esc(', '.join(mancanti)), 'warn')))]


def vista_ong(df_ong_unif: pd.DataFrame, n_organizzazioni: int, estratto: int = 500) -> list:
    if df_ong_unif.empty:
        return [Html(tema.rd(tema.callout(
            'Nessun documento ONG con i filtri correnti. Esegui lo scraper delle ONG o aggiungi un documento a mano.')))]
    d = df_ong_unif.sort_values('data', ascending=False, na_position='last')
    per_ong = d['fonte'].value_counts()
    gruppi = {}
    for nome in sorted(d['fonte'].unique()):
        docs = d[d['fonte'] == nome]
        gruppi[nome] = [Html(tema.rd(tema.nota(f'{fmt_int(len(docs))} documenti per {esc(nome)}')
                                     + tema.doc_cards(docs, n=None, una_colonna=True, estratto=estratto)))]
    return [
        Html(tema.rd(tema.kpi_row([(fmt_int(len(d)), 'comunicati analizzati'),
                                   (fmt_int(n_organizzazioni), 'organizzazioni selezionate')]))),
        Colonne([
            [Pannello('Documenti per organizzazione', [Html(tema.rd(tema.hbars(per_ong, 'ong')))])],
            [Pannello('Più recenti', [Html(tema.rd(tema.doc_cards(d, 6, una_colonna=True, raggruppa=True)))])],
        ], pesi=[1, 1.15]),
        Html(tema.rd(tema.sottotitolo('Documenti per organizzazione'))),
        Selettore("Scegli un'ONG per il dettaglio", gruppi, chiave='ong_dettaglio'),
    ]


# --- RICERCA E ONG -------------------------------------------------------------
ARTICOLI_MAPPA = 12


def testata_ricerca() -> Html:
    return Html(tema.rd(
        tema.sec_head('Ricerca e ONG',
                      'Una nostra proposta per avvicinare gli studi sui diritti digitali alle organizzazioni che se ne '
                      'occupano: quali articoli potrebbero servire a quali ONG.')
        + tema.callout('<strong>I legami sono proposte del radar</strong>, non rapporti dichiarati dagli autori o dalle '
                       'ONG. <strong>Nominata</strong>: OpenAlex trova il nome dell\'ONG nel testo completo (frase non '
                       'verificata). <strong>Affine</strong>: tema in comune e contenuto simile a un documento '
                       'dell\'ONG, da 0,65 a 1. <strong>Scelta da noi</strong>: legame aggiunto a mano.')))


def _data_breve(v) -> str:
    d = pd.to_datetime(v, errors='coerce')
    return '' if pd.isna(d) else f'{d:%d/%m/%Y}'


def vista_ricerca(df: pd.DataFrame, n_mappa: int = ARTICOLI_MAPPA, ong=()) -> list:
    if df.empty:
        return [Html(tema.rd(tema.vuoto('Nessun articolo con i filtri correnti.')))]
    mappa, altri = dati.scegli_per_mappa(df, n_mappa, ong)
    legami = [v for c in df['ong_collegate'] for v in c]
    stati = pd.Series([v['stato'] for v in legami], dtype=str).value_counts()
    articoli = [{'url': r['url'], 'titolo': r['titolo'], 'rivista': r['rivista'], 'autori': r['autori'],
                 'data': _data_breve(r['data_pubblicazione']), 'riassunto': r['testo_completo'],
                 'temi': r['temi'].replace('|', ', '), 'legami': r['ong_collegate']} for r in mappa.to_dict('records')]
    righe = [{'ONG': v['ong'], 'Titolo': r['titolo'], 'Articolo': r['url'],
              'Motivo': (dati.motivo_legame(v) or 'scelta da noi').capitalize(),
              'Somiglianza': v['affine']['somiglianza'] if v['affine'] else None,
              'Stato': 'Confermato' if v['stato'] else 'Proposta',
              'Documento dell\'ONG': v['affine']['titolo'] if v['affine'] else '',
              'Rivista': r['rivista'], 'Data': r['data_pubblicazione']}
             for r in altri.to_dict('records') for v in r['ong_collegate']
             if v['stato'] != 'rimosso' and (not ong or v['ong'] in ong)]
    tabella = pd.DataFrame(righe)
    if righe:
        tabella['Data'] = pd.to_datetime(tabella['Data'], errors='coerce')
        tabella = tabella.sort_values(['Stato', 'Somiglianza'], ascending=[True, False], kind='stable')
    return [
        Html(tema.rd(tema.kpi_row([(fmt_int(len(df)), 'articoli'), (fmt_int(stati.get('', 0)), 'legami proposti'),
                                   (fmt_int(stati.get('confermato', 0)), 'confermati da noi'),
                                   (fmt_int(stati.get('rimosso', 0)), 'tolti da noi')]))),
        Pannello('Mappa', [MappaRicerca({'ong': dati.ONG_COLLEGABILI, 'articoli': articoli})],
                 sottotitolo=f'I {len(mappa)} articoli più rilevanti: prima quelli che nominano un\'ONG e sono anche '
                             'affini a un suo documento, poi i più affini.'),
        Pannello('Altre associazioni',
                 [Tabella(tabella, formati={'Data': 'data', 'Articolo': 'link'}) if righe
                  else Html(tema.rd(tema.vuoto('Nessun\'altra associazione con i filtri correnti.')))],
                 sottotitolo=f'{fmt_int(len(righe))} legami con articoli che non sono nella mappa.',
                 nota='Fonte: <a href="https://openalex.org" target="_blank" rel="noopener">OpenAlex</a>. Solo riviste '
                      'riconosciute, scienze sociali e diritto, con riassunto disponibile. Titoli nella lingua originale. '
                      'Uno studio pubblicato non è per questo una prova conclusiva.'),
    ]


# --- 3. GEOGRAFIA --------------------------------------------------------------
def testata_geo() -> Html:
    return Html(tema.rd(tema.sec_head(
        'Geografia',
        'Ambito geografico assegnato dalla pipeline NLP a ogni documento, per tipologia di contenuto e canale.')))


AREE = dati.AREE


def vista_geo(df: pd.DataFrame, ordine_tipi: list[str]) -> list:
    amb = df['ambito_geografico']
    kpi = tema.kpi_row([(fmt_int(len(df)), 'documenti analizzati'),
                        (fmt_int((amb == 'Italia').sum()), 'Italia'),
                        (fmt_int((amb == 'Europa').sum()), 'Europa'),
                        (fmt_int(amb.isin(['USA / Internazionale', 'Asia']).sum()), 'Mondo')])
    if df.empty:
        return [Html(tema.rd(kpi + tema.vuoto('Nessun documento con i filtri correnti.')))]
    pivot = pd.crosstab(df['canale'], df['ambito_geografico'])
    pivot = pivot[[a for a in AREE if a in pivot.columns] + [c for c in pivot.columns if c not in AREE]]
    pivot = pivot.loc[pivot.sum(axis=1).sort_values(ascending=False).index]
    return [
        Html(tema.rd(kpi)),
        Colonne([
            [Pannello('Distribuzione geografica per tipologia', [Grafico(grafici.geografia_per_tipo(df, ordine_tipi))])],
            [Pannello('Area × canale', [Html(tema.rd(tema.heat_table(pivot, tema.COLORI['geo'])))],
                      sottotitolo='Documenti per canale di raccolta e area')],
        ], pesi=[1.35, 1]),
        Dettagli(f'Elenco di tutti i documenti ({fmt_int(len(df))})', [Tabella(
            df[['data', 'categoria', 'fonte', 'tipo', 'ambito_geografico', 'titolo', 'livello_allarme']],
            formati={'data': 'data'},
            etichette={'data': 'Data', 'categoria': 'Categoria', 'fonte': 'Fonte', 'tipo': 'Tipo',
                       'ambito_geografico': 'Area', 'titolo': 'Titolo', 'livello_allarme': 'Urgenza'})]),
    ]


# --- 4. NETWORK ----------------------------------------------------------------
def testata_network() -> Html:
    return Html(tema.rd(
        tema.sec_head('Network',
                      'Ogni ONG è collegata ai temi di cui si occupa di più e alle notizie che ha pubblicato negli ultimi '
                      f'{dati.GIORNI_RETE} giorni, o negli ultimi 6 mesi se hanno urgenza 4-5. '
                      'Tocca un nome per seguirne i legami.')
        + tema.legenda([dati.GRUPPI_GRAFO[k] for k in ('ONG', 'Tema', 'Notizia', 'NotiziaGenerale')])))


def vista_network(mappa: dict, stats: dict) -> list:
    return [
        Pannello('', [MappaRadar(mappa, 'network')],
                 nota='Trascina lo sfondo per spostarti, usa la rotella o due dita per lo zoom; con il mouse puoi anche '
                      'spostare i nomi. I temi sono quelli assegnati dal radar: un legame tra ONG e tema richiede almeno '
                      f'{dati.MIN_DOCUMENTI_TEMA} documenti negli ultimi 12 mesi e il {dati.MIN_QUOTA_TEMA:.0%} di quelli pubblicati. '
                      'Le notizie di altre fonti, comprese le istituzioni, stanno accanto al loro tema principale. '
                      '"Diritti Digitali" non compare perché è comune a quasi tutti.'),
        Html(tema.rd(tema.kpi_row([(fmt_int(stats['ONG']), 'organizzazioni'),
                                   (fmt_int(stats['Tema']), 'temi'),
                                   (fmt_int(stats['Notizia']), 'notizie ONG'),
                                   (fmt_int(stats['NotiziaGenerale']), 'notizie da altre fonti'),
                                   (fmt_int(stats['archi']), 'legami tra ONG e temi')]))),
    ] + ([Html(tema.rd(tema.nota('Fuori dalla mappa, perché il radar ha raccolto pochi documenti recenti o nessuno: '
                                 + esc(', '.join(stats['fuori'])) + '.')))] if stats['fuori'] else [])


# --- 5. POSIZIONAMENTO ---------------------------------------------------------
def testata_posizionamento() -> Html:
    return Html(tema.rd(
        tema.sec_head('Posizionamento',
                      "Di quali luoghi parlano le ONG, e se lo fanno più in termini giuridici o tecnici. La posizione è "
                      "misurata solo sui loro articoli dell'ultimo anno.")))


def _media_e_numero(media: float, n: int) -> str:
    articoli = f'{n} articolo' if n == 1 else f'{n} articoli'
    return f'{media:+.2f} ({articoli})'.replace('.', ',').replace('-', '−') if n else 'nessun articolo utile'


def vista_posizionamento(articoli: pd.DataFrame, ong: pd.DataFrame) -> list:
    dentro, fuori = ong[ong['in_mappa']], ong[~ong['in_mappa']]
    blocchi = []
    if dentro.empty:
        blocchi.append(Html(tema.rd(tema.callout('Nessuna ONG ha ancora abbastanza articoli per la mappa.', 'warn'))))
    else:
        blocchi.append(Pannello(
            '', [MappaRadar(grafici.mappa_posizionamento(articoli, ong), 'posizionamento')],
            nota='Ogni cerchio è una ONG, nel punto medio dei suoi articoli; la croce mostra il margine di incertezza '
                 '(95%): se due croci si sovrappongono, la differenza può essere casuale. Ogni punto è un articolo. '
                 'Tocca una ONG per vedere i numeri dietro la sua posizione.'))
    pochi = fuori[fuori['articoli'] > 0].sort_values('articoli', ascending=False)
    if len(pochi):
        minimo = dati.MIN_ARTICOLI_POSIZIONE
        tabella = pd.DataFrame({
            'ONG': pochi['nome'], "Articoli nell'ultimo anno": pochi['articoli'],
            'Italia (−1) / Mondo (+1)': [_media_e_numero(r.mondo, r.n_mondo) for r in pochi.itertuples()],
            'Tecnico (−1) / Legale (+1)': [_media_e_numero(r.legale, r.n_legale) for r in pochi.itertuples()]})
        blocchi.append(Pannello(
            'Troppo pochi articoli per la mappa', [Html(tema.rd(tema.tabella_dati(tabella, scroll=False)))],
            f'Servono almeno {minimo} articoli che citano luoghi e {minimo} con parole giuridiche o tecniche. '
            'I valori qui sotto sono solo indicativi.'))
    senza = fuori[fuori['articoli'] == 0]['nome']
    blocchi.append(Html(tema.rd(tema.nota(
        "<strong>Come si calcola.</strong> Italia-Mondo: per ogni articolo, i luoghi citati nel resto del mondo meno quelli "
        "italiani, sul totale; al centro c'è l'Europa. Tecnico-Legale: parole giuridiche meno parole tecniche, sul totale "
        "delle parole trovate. Un articolo che non cita luoghi, o non usa quelle parole, non conta su quell'asse. È una "
        "misura del linguaggio degli articoli raccolti, spesso solo l'inizio del testo: non un giudizio sulla ONG."
        + (f" Senza articoli nell'ultimo anno: {esc(', '.join(senza))}." if len(senza) else '')))))
    return blocchi


# --- 6. TEMI NEL TEMPO ---------------------------------------------------------
def testata_tempo() -> Html:
    return Html(tema.rd(tema.sec_head(
        'Temi nel tempo',
        'A · documenti pubblicati ogni mese, per fonte. B · tendenze dei temi tech e diritti digitali, '
        'per capire quali argomenti crescono o calano.')))


def vista_tempo_a(df_periodo: pd.DataFrame, ordine_fonti: list[str], df_sanzioni: pd.DataFrame) -> list:
    blocchi = [Html(tema.rd(tema.kpi_row([(fmt_int(len(df_periodo)), 'documenti nel periodo selezionato')])))]
    if df_periodo.empty:
        return blocchi + [Html(tema.rd(tema.vuoto('Nessun documento nel periodo selezionato.')))]
    blocchi.append(Pannello('A · Documenti per mese, per fonte',
                            [Grafico(grafici.mensile_per_fonte(dati.conteggio_mensile_per_fonte(df_periodo), ordine_fonti))],
                            sottotitolo='Periodi di maggiore attività regolatoria o giornalistica.'))
    if not df_sanzioni.empty:
        blocchi.append(Pannello('Totale sanzioni (EUR) per mese — solo GPDP/AGCOM', [Grafico(grafici.sanzioni(df_sanzioni))]))
    else:
        blocchi.append(Html(tema.rd(tema.nota(
            'Grafico delle sanzioni: la colonna <code>importo_eur</code> non è presente o non ha valori nei dati '
            'attuali; comparirà automaticamente quando i dati saranno disponibili.'))))
    return blocchi


def _righe_trend(confronto: pd.DataFrame, df_kw: pd.DataFrame, mesi: list[str]) -> str:
    if confronto.empty:
        return tema.vuoto('Nessun tema in questa direzione.')
    righe = []
    for nome, r in confronto.iterrows():
        serie = df_kw[df_kw['tema'] == nome].set_index('mese')['conteggio'].reindex(mesi, fill_value=0).tolist()
        segno = '+' if r['variazione_pct'] > 0 else ''
        cls = 'delta-su' if r['variazione_pct'] > 0 else 'delta-giu'
        righe.append(f'<div class="trend"><span class="trend-n">{esc(nome)}</span>{tema.sparkline(serie)}'
                     f'<span class="trend-v">{r["freq_recente"]:.1f}<small> doc/mese</small> · '
                     f'<span class="{cls}">{segno}{r["variazione_pct"]:.0f}%</span></span></div>')
    return f'<div class="trends">{"".join(righe)}</div>'


def vista_tempo_b(df_kw: pd.DataFrame, livello: str, sotto_attivi: pd.DataFrame) -> list:
    intro = []
    if livello != "Macro-temi" and not sotto_attivi.empty:
        intro.append(Html(tema.rd(tema.nota(
            'Sotto-temi introdotti nel tempo: ' + '; '.join(
                f'<strong>{esc(r["tema"])}</strong> (in {esc(r["padre"])}, dal {esc(r["dal"] or "n.d.")})'
                for _, r in sotto_attivi.iterrows())
            + '. Il trend è <strong>retroattivo</strong>: la pipeline riapplica il registro a tutto lo storico, '
              'quindi i mesi precedenti all\'introduzione sono ricostruiti a posteriori.'))))
    elif livello == "Sotto-temi":
        intro.append(Html(tema.rd(tema.callout('Nessun sotto-tema attivo. Puoi crearne uno dalla scheda Topic emergenti.'))))

    descr = ('Temi rilevati dalla pipeline NLP con approccio ibrido: match lessicale sul lessico curato '
             '(<code>data/utils/temi.csv</code>) più match semantico via embedding, che recupera sinonimi e '
             'parafrasi anche in altre lingue. I temi specifici si cercano nel titolo e all\'inizio del testo. <em>Diritti Digitali</em> è il tema ampio: spetta a ogni documento '
             'pertinente, quindi la sua linea indica il totale.')
    if df_kw.empty:
        return intro + [Pannello('B · Tendenze dei temi nel tempo', [Html(tema.rd(tema.vuoto(
            'Nessun tema rilevato nel periodo selezionato.')))], sottotitolo=descr)]

    ordine = df_kw.groupby('tema')['conteggio'].sum().sort_values(ascending=False).index.tolist()
    nota_cap = (f'Nel grafico i {len(tema.CATEGORICI)} temi più frequenti; gli altri sono nella tabella.'
                if len(ordine) > len(tema.CATEGORICI) else '')
    blocchi = intro + [Pannello('B · Tendenze dei temi nel tempo', [Grafico(grafici.trend_temi(df_kw, ordine))],
                                sottotitolo=descr, nota=nota_cap)]

    esito = dati.confronto_temi(df_kw)
    if esito is None:
        blocchi.append(Html(tema.rd(tema.nota(
            'Dati insufficienti per calcolare crescita e calo (servono almeno 4 mesi distinti).'))))
    else:
        conf, prec, rec = esito
        mesi = sorted(df_kw['mese'].unique())[-6:]
        su = conf[conf['variazione_pct'] > 0].head(5)
        giu = conf[conf['variazione_pct'] < 0].tail(5).sort_values('variazione_pct')
        blocchi.append(Html(tema.rd(tema.sottotitolo(
            f'Variazione della frequenza: {prec[0]}–{prec[1]} → {rec[0]}–{rec[1]}'))))
        blocchi.append(Colonne([
            [Pannello('In crescita', [Html(tema.rd(_righe_trend(su, df_kw, mesi)))])],
            [Pannello('In calo', [Html(tema.rd(_righe_trend(giu, df_kw, mesi)))])],
        ], pesi=[1, 1]))

    tabella = df_kw.pivot_table(index='mese', columns='tema', values='conteggio', fill_value=0).reset_index()
    blocchi.append(Dettagli('Tabella dettagliata · documenti per tema per mese',
                            [Tabella(tabella, etichette={'mese': 'Mese'})]))
    return blocchi


# --- 7. TOPIC EMERGENTI --------------------------------------------------------
VALUTAZIONI = {'coperto': 'Già coperto', 'candidato_sottotema': 'Candidato sotto-tema',
               'fuori_lessico': 'Fuori lessico'}


def testata_topic() -> Html:
    return Html(tema.rd(
        tema.sec_head('Topic emergenti',
                      'Cluster di documenti trovati automaticamente da BERTopic. Sono proposte da validare a mano, '
                      'non temi ufficiali.')
        + tema.callout('Vista esplorativa, distinta dai temi curati: i trend di <em>Temi nel tempo</em> tracciano i '
                       'temi che già conosci (<code>temi.csv</code>); qui la clusterizzazione non supervisionata '
                       'scopre argomenti non previsti, da promuovere eventualmente nel lessico curato. Essendo '
                       'statistica, può cambiare tra un\'esecuzione e l\'altra: da leggere come radar, non come misura.')))


def _etichetta_topic(r) -> str:
    return f"#{int(r['topic_id'])} · " + ', '.join(str(r['parole_chiave']).split(', ')[:3])


def etichette_topic(df_topic: pd.DataFrame) -> dict:
    return {int(r['topic_id']): _etichetta_topic(r) for _, r in df_topic.iterrows()}


def _quota(v) -> str:
    v = pd.to_numeric(v, errors='coerce')
    return '' if pd.isna(v) else f'quota {v * 100:.0f}%'


def tabella_topic(df_topic: pd.DataFrame, df_trend: pd.DataFrame) -> str:
    mesi = []
    if not df_trend.empty:
        tutti = pd.period_range(df_trend['mese'].min(), df_trend['mese'].max(), freq='M').astype(str).tolist()
        mesi = tutti[-12:]
    righe = []
    for _, r in df_topic.sort_values('dimensione', ascending=False).iterrows():
        tid = int(r['topic_id'])
        spark = ''
        if mesi:
            s = df_trend[df_trend['topic_id'] == tid].set_index('mese')['conteggio']
            spark = tema.sparkline(s.reindex(mesi, fill_value=0).tolist(), 110, 28)
        val = str(r.get('valutazione', '') or '')
        pill = (f'<span class="pill p-{esc(val)}">{esc(VALUTAZIONI.get(val, val))}</span>' if val else '')
        sotto = str(r.get('sottotema_esistente', '') or '')
        sotto = '' if sotto.lower() == 'nan' else sotto
        righe.append(
            f'<tr><td class="num">#{tid}</td><td class="num">{fmt_int(r["dimensione"])}</td>'
            f'<td><strong>{esc(r["parole_chiave"])}</strong><div class="es">Es.: {esc(r.get("titoli_esempio", ""))}</div></td>'
            f'<td><div class="es">{esc(r.get("fonti", ""))}</div></td>'
            f'<td>{pill}</td>'
            f'<td>{esc(r.get("padre_proposto", ""))}<div class="es">{_quota(r.get("quota_padre"))}</div></td>'
            f'<td>{esc(sotto) or "—"}<div class="es">{_quota(r.get("quota_sottotema")) if sotto else ""}</div></td>'
            f'<td>{spark}</td></tr>')
    return ('<div class="tbl-wrap"><table class="topics"><thead><tr><th>ID</th><th>Doc.</th>'
            '<th>Parole distintive e titoli d\'esempio</th><th>Fonti</th><th>Confronto con i temi</th>'
            '<th>Macro-tema prevalente</th><th>Sotto-tema prevalente</th><th>Ultimi 12 mesi</th></tr></thead>'
            f'<tbody>{"".join(righe)}</tbody></table></div>')


def vista_topic(df_topic: pd.DataFrame, df_trend: pd.DataFrame) -> list:
    if df_topic.empty:
        return [Html(tema.rd(tema.callout(
            'Nessun report di scoperta trovato. Generalo (offline, periodicamente) con '
            '<code>python nlp/topic_discovery.py</code>: produce <code>data/processed/topic_emergenti.csv</code> '
            'e <code>_trend.csv</code>, che questa vista legge.', 'warn')))]
    return [
        Html(tema.rd(tema.kpi_row([(fmt_int(len(df_topic)), 'topic scoperti'),
                                   (fmt_int(df_topic['dimensione'].sum()), 'documenti raggruppati')]))),
        Pannello('Topic per dimensione', [Html(tema.rd(tabella_topic(df_topic, df_trend)))],
                 sottotitolo='Parole distintive (c-TF-IDF) e titoli d\'esempio dicono di cosa parla ogni cluster. '
                             '<strong>Confronto con i temi</strong>: già coperto da un sotto-tema · candidato '
                             '(dentro un macro-tema ma senza sotto-tema) · fuori lessico (nessun tema lo copre).'),
    ]


def vista_topic_trend(df_topic: pd.DataFrame, df_trend: pd.DataFrame, scelti: list[int]) -> list:
    if df_topic.empty or df_trend.empty or not scelti:
        return []
    etich = etichette_topic(df_topic)
    ordine = [etich[t] for t in scelti if t in etich]
    df_t = df_trend[df_trend['topic_id'].isin(scelti)].copy()
    df_t['Topic'] = df_t['topic_id'].map(etich)
    return [Pannello('Andamento nel tempo', [Grafico(grafici.trend_topic(df_t, ordine))],
                     sottotitolo='Documenti per topic emergente, per mese.')]


def vista_registro(registro: pd.DataFrame) -> list:
    sotto = registro[registro['padre'] != '']
    macro = registro[registro['padre'] == ''][['tema', 'termini', 'soglia', 'stato', 'dal']]
    et = {'tema': 'Tema', 'termini': 'Termini', 'soglia': 'Soglia', 'stato': 'Stato', 'dal': 'Dal',
          'padre': 'Macro-tema', 'origine': 'Origine'}
    return [
        Html(tema.rd(tema.sottotitolo('Registro dei temi') + tema.nota(
            'Un <strong>sotto-tema</strong> specializza uno dei macro-temi (es. <em>Chat Control</em> dentro '
            '<em>Chat e Messaggistica</em>); i suoi documenti contano anche per il macro-tema. I macro-temi sono il '
            'riferimento stabile per trend e gold set e si modificano solo in <code>data/utils/temi.csv</code>.'))),
        Dettagli(f'Sotto-temi registrati ({len(sotto)})',
                 [Tabella(sotto, etichette=et)] if not sotto.empty
                 else [Html(tema.rd(tema.vuoto('Nessun sotto-tema ancora registrato.')))]),
        Dettagli(f'Macro-temi (sola lettura, {len(macro)})', [Tabella(macro, etichette=et)]),
    ]


# --- 8. METODO -----------------------------------------------------------------
def vista_metodo(df_master: pd.DataFrame, stamp: str, statico: bool, scarti: pd.DataFrame, pubblico: bool = False) -> list:
    """pubblico: senza le voci sulle sezioni che il sito non ha e senza l'elenco degli scarti."""
    senza_tema = int((df_master['temi'].fillna('') == '').sum())
    senza_data = int(df_master['data'].isna().sum())
    voci = [
        f'{esc(stamp)}. Dati letti dai file <code>data/processed/*_analyzed.csv</code> (più i documenti ONG '
        f'inseriti a mano); nessun dato viene modificato o aggiunto da questa vista.',
        'Temi, ambito geografico, urgenza, scarto ed entità sono <strong>classificazioni automatiche</strong> '
        'della pipeline NLP, non fatti verificati.',
        f'{fmt_int(senza_tema)} documenti su {fmt_int(len(df_master))} non hanno un tema; '
        f'{fmt_int(senza_data)} non hanno una data di pubblicazione.',
        'Nel network, il collegamento notizia → tema è calcolato per sovrapposizione lessicale: va letto come indicativo.',
        'La mappa di posizionamento misura luoghi citati e parole giuridiche o tecniche negli articoli delle ONG: descrive il '
        'loro linguaggio, non le giudica.',
        '' if pubblico else 'I topic emergenti sono cluster statistici (BERTopic) e possono cambiare tra un\'esecuzione e l\'altra.',
        'Alcuni titoli possono contenere caratteri non leggibili: è un problema di codifica presente nei dati sorgente, '
        'mostrato così com\'è.',
        'L\'urgenza va da 1 a 5 e da 3 in su la notizia è considerata rilevante. È una somma di punti a regole: si parte da 2 '
        'e contano chi pubblica, sorveglianza, persone vulnerabili, nuove leggi, divieti, procedimenti delle '
        'autorità, attacchi e truffe in corso, sanzioni (sempre rilevanti, di più se grandi) e scadenze. '
        'Conta anche il tipo di notizia: decisioni, report e appelli aggiungono un punto, riflessioni e passaggi '
        'intermedi di un procedimento lo tolgono. '
        'Ogni scheda elenca i segnali scattati. È una stima: i pesi sono stati scelti su 188 notizie valutate da una persona. '
        'Le regole precedenti, su 22 notizie tenute da parte, ne segnalavano 8 come rilevanti e 4 lo erano davvero; '
        'quelle attuali non sono ancora state misurate su notizie nuove.',
        'Le notizie sullo stesso fatto sono collegate se escono a pochi giorni di distanza, hanno nomi in comune nel titolo '
        'e testi simili. Ognuna tiene la propria urgenza; quella mostrata per prima è la più urgente. '
        'Il collegamento è automatico e può sbagliare o mancare.',
        '' if pubblico else 'I Segnali vengono da poche persone scelte a mano (<code>data/utils/segnali.csv</code>), con ruolo e motivo dichiarati. '
        'Non sono verificati e restano fuori da ogni altra sezione.',
        f'{fmt_int(len(scarti))} documenti raccolti non sono mostrati: '
        + ', '.join(f'{esc(m).lower()} ({fmt_int(n)})' for m, n in scarti['motivo_scarto'].value_counts().items())
        + ('. Restano nell\'archivio.' if pubblico else '. Restano nell\'archivio e nell\'elenco qui sotto.'),
        'Le correzioni degli operatori vengono salvate in <code>training_data_feedback.csv</code> '
        'e, come le notizie valutate a mano, prevalgono sulle regole in tutte le sezioni.',
        'I titoli segnati come <em>Traduzione automatica</em> possono contenere errori: fa fede il titolo originale.',
    ]
    if pubblico:
        voci.append('I filtri sono fissati ai valori indicati in ogni sezione. Il codice e le regole sono pubblici: '
                    f'<a href="{REPO}" target="_blank" rel="noopener">leggili su GitHub</a>.')
    elif statico:
        voci.append('Questa è una <strong>fotografia statica</strong> del dashboard: i filtri sono fissati ai valori '
                    'indicati in ogni scheda e gli strumenti di correzione sono disponibili solo nel dashboard Streamlit.')
    testo = Html(tema.rd(
        tema.sec_head('Metodo', 'Da dove vengono questi numeri e quali limiti hanno.')
        + '<div class="metodo"><ul>' + ''.join(f'<li>{v}</li>' for v in voci if v) + '</ul></div>'))
    if pubblico:
        return [testo]
    return [testo, Dettagli(f'Documenti non mostrati ({fmt_int(len(scarti))})', [Tabella(
            scarti[['data_pubblicazione', 'fonte', 'titolo', 'motivo_scarto']], formati={'data_pubblicazione': 'data'},
            etichette={'data_pubblicazione': 'Data', 'fonte': 'Fonte', 'titolo': 'Titolo', 'motivo_scarto': 'Motivo'})])]


# --- PRIVACY (solo sito pubblico) ---------------------------------------------------
REPO = 'https://github.com/Draconer00/tech_advocacy_italia'


def vista_privacy() -> list:
    voci = [
        'Questo sito non usa cookie, statistiche o pubblicità e non ha moduli da compilare. Caratteri e grafici sono '
        'dentro il sito: aprendolo il tuo browser non contatta altri servizi.',
        'Le pagine sono ospitate da GitHub Pages. GitHub registra l\'indirizzo IP di chi le visita per motivi di sicurezza: '
        '<a href="https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages#data-collection" '
        'target="_blank" rel="noopener">cosa dichiara GitHub</a>. Chi cura il radar non vede quei dati.',
        'I link alle fonti portano su altri siti, che hanno le proprie regole.',
        'Di ogni articolo mostriamo titolo, link e al massimo un breve estratto: i testi restano di chi li ha scritti.',
        f'Per segnalare un errore o chiedere una rimozione <a href="{REPO}/issues" target="_blank" rel="noopener">apri una '
        'segnalazione su GitHub</a>. È pubblica: non scriverci dati personali.',
    ]
    return [Html(tema.rd(tema.sec_head('Privacy e contatti', 'Cosa succede quando apri questo sito.')
                         + '<div class="metodo"><ul>' + ''.join(f'<li>{v}</li>' for v in voci) + '</ul></div>'))]
