"""
Grafici del radar: funzioni pure dati -> figura Plotly (o dati per le mappe).
Usate identiche da dashboard Streamlit ed export HTML; lo stile viene da app/tema.py.
"""
from __future__ import annotations

import hashlib
import json

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from nlp.allarme import SOGLIA_IMPORTANTE

try:
    from . import tema
    from .dati import GRUPPI_GRAFO
    from .tema import COLORI
except ImportError:  # eseguito come script / da Streamlit (cartella app nel path)
    import tema
    from dati import GRUPPI_GRAFO
    from tema import COLORI

ALTEZZA = 340


def _asse_mesi(fig: go.Figure) -> go.Figure:
    """Mesi 'YYYY-MM' mostrati come 05/2026 (Plotly li leggerebbe come date in inglese)."""
    fig.update_xaxes(type='category', categoryorder='category ascending')
    return fig


def timeline_giornaliera(df: pd.DataFrame) -> go.Figure:
    """Eventi per giorno: in rosso la quota con urgenza 4 o 5."""
    d = df.dropna(subset=['data']).copy()
    d['serie'] = (d['livello_allarme'].fillna(1) >= SOGLIA_IMPORTANTE).map({True: 'Urgenza 4-5', False: 'Altri documenti'})
    g = d.groupby(['data', 'serie']).size().reset_index(name='conteggio')
    fig = px.bar(g, x='data', y='conteggio', color='serie', barmode='stack',
                 category_orders={'serie': ['Altri documenti', 'Urgenza 4-5']},
                 color_discrete_map={'Altri documenti': COLORI['accent'], 'Urgenza 4-5': COLORI['alarm']},
                 labels={'data': '', 'conteggio': 'Documenti', 'serie': ''})
    fig.update_traces(hovertemplate='%{x|%d/%m/%Y}<br>%{y} documenti<extra>%{fullData.name}</extra>')
    fig.update_xaxes(type='date', tickformat='%d/%m')
    fig.update_layout(hovermode='x unified')
    return tema.stile(fig, ALTEZZA)


def geografia_per_tipo(df: pd.DataFrame, ordine_tipi: list[str]) -> go.Figure:
    d = df.copy()
    d['tipo'] = tema.piega_categorie(d['tipo'], ordine_tipi)
    g = d.groupby(['ambito_geografico', 'tipo']).size().reset_index(name='conteggio')
    ordine_aree = [a for a in ['Italia', 'Europa', 'USA / Internazionale', 'Asia']
                   if a in set(g['ambito_geografico'])] + \
        sorted(set(g['ambito_geografico']) - {'Italia', 'Europa', 'USA / Internazionale', 'Asia'})
    fig = px.bar(g, x='ambito_geografico', y='conteggio', color='tipo', barmode='stack',
                 color_discrete_map=tema.colori_per(ordine_tipi),
                 category_orders={'ambito_geografico': ordine_aree, 'tipo': ordine_tipi + ['Altro']},
                 labels={'conteggio': 'Documenti', 'ambito_geografico': '', 'tipo': ''})
    fig.update_traces(hovertemplate='%{x}<br>%{y} documenti<extra>%{fullData.name}</extra>')
    return tema.stile(fig, 380)


def mensile_per_fonte(df_conteggi: pd.DataFrame, ordine_fonti: list[str]) -> go.Figure:
    d = df_conteggi.copy()
    d['fonte'] = tema.piega_categorie(d['fonte'], ordine_fonti)
    d = d.groupby(['mese', 'fonte'], as_index=False)['conteggio'].sum()
    fig = px.bar(d, x='mese', y='conteggio', color='fonte', barmode='stack',
                 color_discrete_map=tema.colori_per(ordine_fonti),
                 category_orders={'fonte': ordine_fonti + ['Altro']},
                 labels={'mese': '', 'conteggio': 'Documenti', 'fonte': ''})
    fig.update_traces(hovertemplate='%{x}<br>%{y} documenti<extra>%{fullData.name}</extra>')
    fig.update_layout(hovermode='x unified')
    return tema.stile(_asse_mesi(fig), 380)


def sanzioni(df_sanzioni: pd.DataFrame) -> go.Figure:
    fig = px.line(df_sanzioni, x='mese', y='importo_eur', markers=True,
                  labels={'mese': '', 'importo_eur': 'Importo totale (€)'})
    fig.update_traces(line_color=COLORI['accent'], marker_color=COLORI['accent'],
                      hovertemplate='%{x}<br>%{y:,.0f} €<extra></extra>')
    return tema.stile(_asse_mesi(fig), 300)


def trend_temi(df_kw: pd.DataFrame, ordine_temi: list[str]) -> go.Figure:
    """Linee mese x tema. Massimo 8 serie (palette categorica): i temi oltre
    l'ottavo per volume sono esclusi dal grafico e restano nella tabella."""
    tenuti = ordine_temi[:len(tema.CATEGORICI)]
    d = df_kw[df_kw['tema'].isin(tenuti)]
    fig = px.line(d, x='mese', y='conteggio', color='tema', markers=True,
                  color_discrete_map=tema.colori_per(tenuti), category_orders={'tema': tenuti},
                  labels={'mese': '', 'conteggio': 'Documenti che trattano il tema', 'tema': ''})
    fig.update_traces(hovertemplate='%{y}<extra>%{fullData.name}</extra>')
    fig.update_layout(hovermode='x unified')
    return tema.stile(_asse_mesi(fig), 400)


def trend_topic(df_t: pd.DataFrame, ordine: list[str]) -> go.Figure:
    fig = px.line(df_t.sort_values('mese'), x='mese', y='conteggio', color='Topic', markers=True,
                  color_discrete_map=tema.colori_per(ordine), category_orders={'Topic': ordine},
                  labels={'mese': '', 'conteggio': 'Documenti', 'Topic': ''})
    fig.update_traces(hovertemplate='%{y}<extra>%{fullData.name}</extra>')
    fig.update_layout(hovermode='x unified', legend=dict(orientation='v', y=1, yanchor='top',
                                                         x=1.01, xanchor='left'))
    return tema.stile(_asse_mesi(fig), 380)


# --- MAPPE (app/mappa_radar.js) -------------------------------------------------
# Riquadro di riferimento della rete, in pixel: quello di un portatile piccolo.
# Riquadri della rete per schermi larghi, tablet e telefono: larghezza, altezza e, per i nomi
# di ONG e temi, mezza larghezza di un carattere e mezza altezza (in pixel).
_RIQUADRI = [(1100, 506, (3.8, 23), (3.35, 13.5)), (600, 640, (3.2, 18.5), (2.95, 12)), (330, None, (3.2, 18.5), (2.95, 12))]


def _attrai(raggi: np.ndarray, archi: list[tuple[int, int]]) -> np.ndarray:
    """Forma della rete: chi è collegato si avvicina, gli altri si respingono.
    Stesso grafo, stesse posizioni: la partenza casuale ha un seme fisso."""
    p = np.random.default_rng(42).normal(size=(len(raggi), 2)) * 300
    minime = raggi[:, None] + raggi[None, :] + 18
    a, b = np.array(archi, int).reshape(-1, 2).T
    for t in range(600):
        d = p[:, None] - p[None, :]
        dist = np.sqrt((d ** 2).sum(-1)) + 1e-6
        spinta = 5200 / dist + np.maximum(0, minime - dist) * 6
        np.fill_diagonal(spinta, 0)
        forza = (d / dist[..., None] * spinta[..., None]).sum(1) / 6 - p * .045
        lungo = p[a] - p[b]
        tiro = lungo * (.10 * (1 - (raggi[a] + raggi[b] + 34) / (np.sqrt((lungo ** 2).sum(1)) + 1e-6)))[:, None]
        np.add.at(forza, a, -tiro)
        np.add.at(forza, b, tiro)
        passo = 40 * (1 - t / 600) + .5
        p += forza * np.minimum(1, passo / (np.sqrt((forza ** 2).sum(1)) + 1e-6))[:, None]
    return p


def _separa(p: np.ndarray, ingombri: np.ndarray, archi: list[tuple[int, int]], larga: float, alta: float) -> np.ndarray:
    """Ogni nodo si fa spazio per il suo nome (`ingombri`: mezza larghezza e mezza altezza)."""
    n, caso = len(p), np.random.default_rng(0)
    a, b = np.array(archi, int).reshape(-1, 2).T
    fine = [larga, alta] - ingombri
    p = ingombri + (p - p.min(0)) / np.ptp(p, axis=0) * (fine - ingombri)
    somma = ingombri[:, None] + ingombri[None, :]
    alto = np.triu(np.ones((n, n), bool))[..., None]
    for t in range(2500):
        # Gli ingombri crescono a poco a poco: così i nodi scivolano al loro posto senza incastrarsi.
        crescita = min(1, .35 + t / 700)
        d = p[:, None] - p[None, :]
        entra = somma * crescita + (2 if crescita == 1 else 0) - np.abs(d)
        np.einsum('iij->ij', entra)[:] = -1
        coperti = (entra > 0).all(-1)
        if crescita == 1 and not coperti.any():
            break
        verso = np.where((d > 0) | ((d == 0) & alto), 1, -1)
        # Si spostano lungo il lato dove basta meno strada.
        lato = np.argmin(entra / [max(1, larga / alta), 1], axis=-1)
        passo = (np.where(np.arange(2) == lato[..., None], entra, 0) * coperti[..., None] * verso).sum(1) * .3
        if crescita < 1:
            tiro = (p[b] - p[a]) * .01
            np.add.at(passo, a, tiro)
            np.add.at(passo, b, -tiro)
        elif t % 60 < 30:  # piccole scosse (a seme fisso) a chi è rimasto incastrato
            passo += caso.normal(size=p.shape) * 8 * coperti.any(1)[:, None]
        p = np.clip(p + passo, ingombri, fine)
    return p


def _in_righe(p: np.ndarray, ingombri: np.ndarray, larga: float) -> tuple[np.ndarray, float]:
    """Schermi stretti: i nomi in righe, dall'alto in basso come nella rete. Restituisce anche l'altezza."""
    restano, righe = np.argsort(p[:, 1], kind='stable').tolist(), []
    while restano:
        riga = [restano.pop(0)]
        # Tra i vicini in altezza che ci stanno, prima quelli alti uguali e più larghi: righe piene, mappa più corta.
        while adatti := [i for i in restano[:14] if 2 * ingombri[riga + [i], 0].sum() + 6 * len(riga) <= larga]:
            riga.append(max(adatti, key=lambda i: (ingombri[i, 1] == ingombri[riga[0], 1], ingombri[i, 0])))
            restano.remove(riga[-1])
        righe.append(riga)
    xy, y = np.zeros_like(p), 0.
    for riga in righe:
        riga.sort(key=lambda i: p[i, 0])
        mezza, vuoto = ingombri[riga, 1].max(), (larga - 2 * ingombri[riga, 0].sum()) / (len(riga) + 1)
        x = vuoto
        for i in riga:
            xy[i] = x + ingombri[i, 0], y + mezza
            x += 2 * ingombri[i, 0] + vuoto
        y += 2 * mezza + 5
    # Con pochi nomi le righe si allargano in altezza, per dare spazio alle notizie.
    alta = max(y, larga * 1.6)
    xy[:, 1] *= alta / y
    return xy, alta


def _firma(d: dict) -> dict:
    """Impronta dei dati: se non cambia, la mappa già aperta non riparte da capo."""
    testo = json.dumps(d, ensure_ascii=False, sort_keys=True, default=str)
    return {**d, 'firma': hashlib.md5(testo.encode('utf-8')).hexdigest()}


def _data(v) -> str:
    d = pd.to_datetime(v, errors='coerce')
    return '' if pd.isna(d) else f'{d:%d/%m/%Y}'


def mappa_rete(G) -> dict:
    """Grafo di dati.costruisci_grafo -> dati per la mappa: ONG e temi con una posizione,
    ogni notizia attorno al primo nodo a cui è legata."""
    cardini = [n for n, d in G.nodes(data=True) if d['group'] in ('ONG', 'Tema')]
    posto = {n: i for i, n in enumerate(cardini)}
    figli: dict = {n: [] for n in cardini}
    for n, d in G.nodes(data=True):
        if n not in posto:
            figli[next(iter(G.neighbors(n)))].append(n)
    # Le notizie girano a spirale attorno al loro nodo: il gruppo cresce con la radice del numero.
    interno = np.array([13. if G.nodes[n]['group'] == 'ONG' else 9. for n in cardini])
    raggi = interno + np.array([7.5 * np.sqrt(len(figli[n])) + (10 if figli[n] else 8) for n in cardini])
    archi = [(posto[a], posto[b]) for a, b in G.edges() if a in posto and b in posto]
    # Chi non ha legami diretti sta vicino ai nodi con cui condivide notizie: da solo finirebbe
    # lontano e la mappa si schiaccerebbe per farcelo stare.
    soli = set(range(len(cardini))) - {i for arco in archi for i in arco}
    vicini = archi + sorted({(posto[n], posto[v]) for n in cardini if posto[n] in soli
                             for m in G.neighbors(n) for v in G.neighbors(m) if v != n})
    # ONG: cerchio con il nome sotto; temi: il nome sta sul nodo.
    forma, posti, riquadri = _attrai(raggi, vicini), [], []
    nuvole = np.array([7.5 * len(figli[n]) ** .5 + 12 if figli[n] else 0 for n in cardini])[:, None]
    for larga, alta, m_ong, m_tema in _RIQUADRI:
        misure = [(m_ong, 4) if G.nodes[n]['group'] == 'ONG' else (m_tema, 11) for n in cardini]
        ingombri = np.array([[len(n) * m[0] + bordo, m[1]] for n, (m, bordo) in zip(cardini, misure)])
        if alta:
            # Anche le notizie attorno al nodo hanno il loro spazio, così i gruppi non si mescolano.
            xy = _separa(forma, np.maximum(ingombri, nuvole), vicini, larga, alta)
        else:
            xy, alta = _in_righe(forma, ingombri, larga)
        xy[:, 1] -= [m_ong[1] / 2 if G.nodes[n]['group'] == 'ONG' else 0 for n in cardini]  # posto per il nome sotto
        posti.append(xy.round(1).tolist())
        riquadri.append([larga, round(float(alta), 1)])
    nodi = []
    for i, (n, r) in enumerate(zip(cardini, interno)):
        d = G.nodes[n]
        nodi.append({'nome': n, 'posti': [xy[i] for xy in posti], 'gruppo': d['group'],
                     'r': float(r) + (min(8, len(figli[n]) ** .5) if d['group'] == 'ONG' else 0),
                     'testo': d.get('testo', ''), 'url': '', 'padre': None})
    for n in cardini:
        for j, m in enumerate(figli[n]):
            d = G.nodes[m]
            nodi.append({'nome': d['titolo'], 'giro': round(j * 2.39996, 2), 'dist': round(7.5 * j ** .5, 1), 'r': 3.2, 'gruppo': d['group'],
                         'sotto': ' · '.join(x for x in (d.get('fonte', ''), _data(d.get('data'))) if x),
                         'url': d.get('url', ''), 'padre': posto[n]})
            archi += [(posto[v], len(nodi) - 1) for v in G.neighbors(m)]
    forme = {'ONG': 'cerchio', 'Tema': 'pillola'}
    return _firma({
        'descrizione': f'Rete di {len(cardini)} ONG e temi con le notizie collegate. Usa il menu "Vai a" per scegliere '
                       'un elemento e leggerne i collegamenti.',
        'assi': None, 'riquadri': riquadri, 'spostabili': True, 'nodi': nodi, 'archi': archi,
        'gruppi': {g: {'colore': c, 'nome': nome, 'forma': forme.get(g, 'punto')}
                   for g, (c, nome) in GRUPPI_GRAFO.items()}})


def _conta(n: int, uno: str, molti: str) -> str:
    return f'{n} {uno if n == 1 else molti}'


def _perche_posizione(ong, articoli: pd.DataFrame) -> str:
    """I numeri dietro la posizione di una ONG, in parole."""
    mondo, legale = articoli['mondo'].dropna(), articoli['legale'].dropna()
    parole = [f'{nome}: {", ".join(elenco)}' for nome, elenco in
              (('giuridiche', ong.giuridiche), ('tecniche', ong.tecniche)) if elenco]
    return (f"Luoghi: su {len(mondo)} articoli che ne citano, {(mondo < -1/3).sum()} soprattutto l'Italia, "
            f"{(mondo.abs() <= 1/3).sum()} l'Europa o più aree, {(mondo > 1/3).sum()} il resto del mondo. "
            f"Parole: su {len(legale)} articoli, {(legale > 0).sum()} più giuridici, {(legale < 0).sum()} più tecnici, "
            f"{(legale == 0).sum()} in pari. Più frequenti, {'; '.join(parole)}.")


def mappa_posizionamento(articoli: pd.DataFrame, ong: pd.DataFrame) -> dict:
    """Piano Italia-Mondo (x) / Tecnico-Legale (y), sempre da -1 a 1: ONG nel punto medio dei
    loro articoli con il margine di incertezza, articoli misurati su entrambi gli assi come punti."""
    c = ong[ong['in_mappa']]
    nodi = [{'nome': r.nome, 'x': round(r.mondo, 3), 'y': round(-r.legale, 3),
             'margine': [round(r.margine_mondo, 3), round(r.margine_legale, 3)],
             'r': round(7 + min(120., r.articoli) ** .5 * 1.1, 1), 'gruppo': 'ONG', 'padre': None,
             'sotto': f"{r.articoli} articoli nell'ultimo anno",
             'testo': _perche_posizione(r, articoli[articoli['nome_organizzazione'] == r.nome])}
            for r in c.itertuples()]
    posto = {n['nome']: i for i, n in enumerate(nodi)}
    archi = []
    d = articoli[articoli['nome_organizzazione'].isin(posto)].dropna(subset=['mondo', 'legale'])
    for r in d.sort_values('data_pubblicazione', ascending=False).itertuples():
        archi.append((posto[r.nome_organizzazione], len(nodi)))
        parole = (f'{_conta(len(r.giuridiche), "parola giuridica", "parole giuridiche")}, '
                  f'{_conta(len(r.tecniche), "tecnica", "tecniche")}')
        nodi.append({'nome': str(r.titolo), 'x': round(r.mondo, 3), 'y': round(-r.legale, 3), 'r': 0.0,
                     'gruppo': 'Notizia', 'padre': None, 'url': str(r.url),
                     'sotto': f'{r.nome_organizzazione} · {_data(r.data_pubblicazione)} · {parole}'})
    return _firma({
        'descrizione': f'Piano con {len(c)} ONG tra Italia e mondo, tecnica e diritto. Usa il menu "Vai a" per scegliere '
                       'una ONG e leggerne gli articoli.',
        'assi': {'sx': 'Italia', 'dx': 'Mondo', 'su': 'Legale', 'giu': 'Tecnico'}, 'spostabili': False,
        'nodi': nodi, 'archi': archi,
        'gruppi': {'ONG': {'colore': COLORI['ong'], 'nome': 'ONG', 'forma': 'cerchio'},
                   'Notizia': {'colore': '#7c93b8', 'nome': 'Articoli misurati su entrambi gli assi', 'forma': 'punto'}}})
