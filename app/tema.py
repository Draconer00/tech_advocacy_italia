"""
Sistema visivo condiviso del Radar Diritti Digitali.

Un'unica fonte per token di colore, font, CSS dei componenti, template Plotly e
generatori HTML. La usano sia la dashboard Streamlit (app/dashboard.py) sia
l'export statico per i beta tester (app/export_html.py): così le due viste
restano allineate per costruzione e una modifica estetica si fa in un posto solo.

Nessuna dipendenza da Streamlit: qui ci sono solo stringhe HTML/CSS e Plotly.
"""
from __future__ import annotations

import base64
import html
import json
import math
from datetime import date
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio

from nlp.allarme import SOGLIA_IMPORTANTE, SOGLIA_RILEVANTE

# --- TOKEN -------------------------------------------------------------------
COLORI = {
    'bg': '#ffffff', 'surface': '#ffffff', 'soft': '#f3f6fb', 'ink': '#0c1c2e', 'muted': '#4d5c6c',
    'line': '#d9e0e8', 'accent': '#1f4fd8', 'accent_soft': '#e7edfd',
    'ong': '#1f4fd8', 'geo': '#0f766e', 'alarm': '#b42318',
}

# Palette categorica (identità delle serie), validata con il validator del
# metodo dataviz su superficie bianca: separazione CVD tra adiacenti >= 8.9,
# visione normale >= 21.6. Lo slot 4 (giallo) è sotto 3:1 di contrasto, quindi
# i grafici hanno sempre legenda + tooltip. Ordine fisso: mai ciclare oltre 8,
# le serie in eccesso si piegano in "Altro" (vedi piega_categorie).
CATEGORICI = ['#2f78b5', '#e07034', '#1f9e78', '#d99a0b',
              '#d0679a', '#3a8a2e', '#6a58c9', '#cf4a46']
COLORE_ALTRO = '#9aa3ab'

FONT_DISPLAY = '"Bricolage Grotesque", "IBM Plex Sans", system-ui, sans-serif'
FONT_BODY = '"IBM Plex Sans", system-ui, -apple-system, "Segoe UI", sans-serif'
FONT_MONO = '"IBM Plex Mono", ui-monospace, Consolas, monospace'
# File in app/font (licenza OFL, sottoinsieme latino): l'export li porta con sé e non contatta nessuno.
FILE_FONT = [('Bricolage Grotesque', '600 700', 'bricolage-grotesque'), ('IBM Plex Sans', '400 600', 'ibm-plex-sans'),
             ('IBM Plex Mono', '400', 'ibm-plex-mono-400'), ('IBM Plex Mono', '500', 'ibm-plex-mono-500')]

TITOLO = 'Radar Diritti Digitali'
LEDE = ('Privacy, intelligenza artificiale e diritti digitali in Italia e in Europa: '
        'cosa pubblicano istituzioni, ONG e stampa, raccolto e classificato in automatico.')

# Sezioni del sito, nell'ordine del menu: identiche in dashboard e nell'export.
# (id, etichetta, indirizzo, descrizione per la homepage)
SEZIONI = [
    ('inizio', 'Home', '', ''),
    ('cerca', 'Cerca', 'cerca', 'Una parola o una frase in tutto lo storico delle notizie'),
    ('home', 'Panoramica', 'panoramica', 'Le notizie rilevanti da tutte le fonti, con il punteggio di urgenza'),
    ('consultazioni', 'Si può intervenire', 'consultazioni', 'Le consultazioni europee ancora aperte, in ordine di scadenza'),
    ('ong', 'Campagne ONG', 'campagne-ong', 'Cosa pubblicano le organizzazioni monitorate'),
    ('ricerca', 'Ricerca e ONG', 'ricerca', 'Gli studi recenti e le ONG a cui potrebbero servire'),
    ('segnali', 'Segnali', 'segnali', 'Poche voci che possono anticipare le notizie: contenuti non verificati'),
    ('geografia', 'Geografia', 'geografia', 'Dove avvengono i fatti: Italia, Europa, resto del mondo'),
    ('network', 'Network', 'network', 'La rete che lega ONG, temi e notizie'),
    ('posizionamento', 'Posizionamento', 'posizionamento', 'Le ONG tra Italia e mondo, tecnica e diritto'),
    ('tempo', 'Temi nel tempo', 'temi', 'Quali temi crescono e quali calano, mese per mese'),
    ('topic', 'Topic emergenti', 'topic', 'Gli argomenti nuovi che il radar sta scoprendo'),
    ('metodo', 'Metodo', 'metodo', 'Come sono prodotti i dati e cosa viene scartato'),
]


def _asset(nome: str) -> str:
    return (Path(__file__).parent / nome).read_text(encoding='utf-8')


# --- CSS ---------------------------------------------------------------------
def css_componenti() -> str:
    return _asset('componenti.css')


def css_font() -> str:
    """I caratteri dentro la pagina, per chi la apre senza passare da Google."""
    def dati(nome: str) -> str:
        return base64.b64encode((Path(__file__).parent / 'font' / f'{nome}.woff2').read_bytes()).decode()
    return ''.join(f'@font-face{{font-family:"{famiglia}";font-weight:{peso};font-display:swap;'
                   f'src:url(data:font/woff2;base64,{dati(nome)}) format("woff2")}}' for famiglia, peso, nome in FILE_FONT)


def css_streamlit() -> str:
    """Blocco <style> da iniettare una volta in cima alla dashboard."""
    return f'<style>{css_componenti()}{_asset("streamlit.css")}</style>'


# --- PLOTLY ------------------------------------------------------------------
def _registra_template() -> None:
    t = go.layout.Template()
    t.layout = go.Layout(
        font=dict(family=FONT_BODY, size=13, color=COLORI['ink']),
        paper_bgcolor=COLORI['surface'], plot_bgcolor=COLORI['surface'],
        colorway=CATEGORICI,
        margin=dict(l=8, r=8, t=12, b=8),
        hoverlabel=dict(bgcolor=COLORI['surface'], bordercolor=COLORI['line'],
                        font=dict(family=FONT_BODY, size=13, color=COLORI['ink'])),
        legend=dict(orientation='h', yanchor='bottom', y=1.02, xanchor='left', x=0,
                    font=dict(size=13, color=COLORI['muted']), title_text=''),
        xaxis=dict(showgrid=False, linecolor=COLORI['line'], ticks='outside',
                   tickcolor=COLORI['line'], ticklen=4,
                   tickfont=dict(size=12, color=COLORI['muted']),
                   title_font=dict(size=12.5, color=COLORI['muted']), automargin=True),
        yaxis=dict(gridcolor=COLORI['line'], zeroline=False, linecolor=COLORI['line'],
                   tickfont=dict(size=12, color=COLORI['muted']),
                   title_font=dict(size=12.5, color=COLORI['muted']), automargin=True),
        bargap=0.25,
    )
    # 2px di superficie tra segmenti/barre adiacenti
    t.data.bar = [go.Bar(marker=dict(line=dict(color=COLORI['surface'], width=1.5)))]
    t.data.scatter = [go.Scatter(line=dict(width=2), marker=dict(size=7))]
    pio.templates['radar'] = t


_registra_template()


def stile(fig: go.Figure, altezza: int = 340) -> go.Figure:
    """Applica il template del radar e un'altezza fissa (uguale nei due target)."""
    fig.update_layout(template='radar', height=altezza, title=None, plot_bgcolor=COLORI['surface'])
    return fig


def colori_per(entita: list[str]) -> dict[str, str]:
    """Colore stabile per entità, nell'ordine dato (mai per rank del filtro)."""
    mappa = {e: CATEGORICI[i] for i, e in enumerate(entita[:len(CATEGORICI)])}
    mappa['Altro'] = COLORE_ALTRO
    return mappa


def piega_categorie(serie: pd.Series, ordine: list[str], massimo: int = 8) -> pd.Series:
    """Tiene le prime `massimo - 1` categorie di `ordine` e piega il resto in 'Altro'
    (se servono più di `massimo` slot): nessun nono colore generato."""
    presenti = [c for c in ordine if c in set(serie.dropna())]
    if len(presenti) <= massimo:
        return serie
    tenute = set(ordine[:massimo - 1])
    return serie.where(serie.isin(tenute), 'Altro')


# --- GENERATORI HTML -----------------------------------------------------------
def esc(valore) -> str:
    if valore is None or (isinstance(valore, float) and math.isnan(valore)):
        return ''
    return html.escape(str(valore), quote=True)


def rd(contenuto: str) -> str:
    """Avvolge un frammento nel contenitore dei componenti."""
    return f'<div class="rd">{contenuto}</div>'


def fmt_int(n) -> str:
    return f'{int(n):,}'.replace(',', '.')


def kpi_row(voci: list[tuple]) -> str:
    """voci: (valore, etichetta) o (valore, etichetta, 'alto'|'small')."""
    celle = []
    for voce in voci:
        valore, etichetta = voce[0], voce[1]
        variante = voce[2] if len(voce) > 2 else ''
        cls_kpi = ' kpi-alto' if variante == 'alto' else ''
        cls_n = ' kpi-small' if variante == 'small' else ''
        celle.append(f'<div class="kpi{cls_kpi}"><span class="kpi-n{cls_n}">{esc(valore)}</span>'
                     f'<span class="kpi-l">{esc(etichetta)}</span></div>')
    return f'<div class="kpis">{"".join(celle)}</div>'


def hero(titolo: str, evidenza: str, lede: str, stamp: str) -> str:
    """Apertura della homepage: titolo grande, cerchi di un radar, linea e presentazione."""
    cerchi = ''.join(f'<circle cx="200" cy="200" r="{r}" fill="none" stroke="currentColor" stroke-opacity="{o}"/>'
                     for r, o in ((40, .55), (80, .42), (120, .3), (160, .22), (198, .15)))
    spicchio = '<path d="M200 200L200 2A198 198 0 0 1 340 60Z" fill="currentColor" fill-opacity=".09"/>'
    return (f'<header class="hero"><svg viewBox="0 0 400 400" aria-hidden="true">{spicchio}{cerchi}</svg>'
            f'<h1>{esc(titolo)} <em>{esc(evidenza)}</em></h1></header>'
            f'<div class="hero-riga"><span class="stamp">Tech Advocacy Italia<br>{esc(stamp)}</span>'
            f'<p class="lede">{esc(lede)}</p></div>')


def piede(stamp: str, privacy: bool = False) -> str:
    link = ' · <a href="#privacy">Privacy e contatti</a>' if privacy else ''
    return (f'<footer class="piede"><span>Tech Advocacy Italia · {esc(TITOLO)}{link}</span><span>{esc(stamp)}</span>'
            '<span>Classificazione automatica: può contenere errori. Verifica sempre la fonte.</span></footer>')


def sec_head(titolo: str, testo: str = '') -> str:
    p = f'<p>{testo}</p>' if testo else ''
    return f'<header class="sec-head"><h2>{esc(titolo)}</h2>{p}</header>'


def panel_head(titolo: str, sottotitolo: str = '') -> str:
    p = f'<p>{sottotitolo}</p>' if sottotitolo else ''
    return f'<div class="panel-h"><h3>{esc(titolo)}</h3>{p}</div>'


def sottotitolo(testo: str) -> str:
    return f'<h3 class="sub">{esc(testo)}</h3>'


def nota(testo_html: str) -> str:
    return f'<p class="nota">{testo_html}</p>'


def callout(testo_html: str, tipo: str = 'info') -> str:
    cls = ' callout-warn' if tipo == 'warn' else ''
    return f'<div class="callout{cls}">{testo_html}</div>'


def vuoto(testo: str) -> str:
    return f'<p class="vuoto">{esc(testo)}</p>'


def legenda(voci: list[tuple[str, str]]) -> str:
    return '<div class="legenda">' + ''.join(
        f'<span><i style="background:{c}"></i>{esc(t)}</span>' for c, t in voci) + '</div>'


def hbars(serie: pd.Series, colore: str = 'accent', massimo: int | None = None) -> str:
    """Barre orizzontali HTML da una Series etichetta -> conteggio (già ordinata)."""
    if serie.empty:
        return vuoto('Nessun documento.')
    if massimo:
        serie = serie.head(massimo)
    top = max(float(serie.max()), 1.0)
    righe = []
    for etichetta, valore in serie.items():
        larghezza = 100.0 * float(valore) / top
        righe.append(f'<div class="hbar" title="{esc(etichetta)}: {fmt_int(valore)}">'
                     f'<span class="hbar-lbl">{esc(etichetta)}</span>'
                     f'<span class="hbar-track"><span class="hbar-fill b-{colore}" style="width:{larghezza:.1f}%"></span></span>'
                     f'<span class="hbar-val">{fmt_int(valore)}</span></div>')
    return f'<div class="hbars">{"".join(righe)}</div>'


def heat_table(pivot: pd.DataFrame, colore: str = COLORI['accent']) -> str:
    """Tabella a intensità (righe x colonne di conteggi)."""
    if pivot.empty:
        return vuoto('Nessun dato.')
    massimo = max(float(pivot.values.max()), 1.0)
    testa = ''.join(f'<th>{esc(c)}</th>' for c in pivot.columns)
    righe = []
    for indice, riga in pivot.iterrows():
        celle = []
        for valore in riga.values:
            v = int(valore)
            if v <= 0:
                celle.append('<td class="hm">·</td>')
            else:
                alfa = 0.08 + 0.85 * (v / massimo)
                celle.append(f'<td class="hm hm-on" style="background:color-mix(in srgb,{colore} '
                             f'{alfa * 100:.0f}%,transparent)">{fmt_int(v)}</td>')
        righe.append(f'<tr><th scope="row">{esc(indice)}</th>{"".join(celle)}</tr>')
    return (f'<div class="tbl-wrap"><table class="heat"><thead><tr><th></th>{testa}</tr></thead>'
            f'<tbody>{"".join(righe)}</tbody></table></div>')


def sparkline(valori: list[float], larghezza: int = 120, altezza: int = 30) -> str:
    if not valori:
        return ''
    top = max(max(valori), 1)
    n = len(valori)
    passo = (larghezza - 6) / max(n - 1, 1)
    punti = [(3 + i * passo, altezza - 4 - (v / top) * (altezza - 8)) for i, v in enumerate(valori)]
    linea = ' '.join(f'{x:.1f},{y:.1f}' for x, y in punti)
    area = f'3,{altezza - 4} {linea} {punti[-1][0]:.1f},{altezza - 4}'
    ux, uy = punti[-1]
    return (f'<svg class="spark" viewBox="0 0 {larghezza} {altezza}" aria-hidden="true">'
            f'<polygon points="{area}" class="spark-area"/><polyline points="{linea}" class="spark-line"/>'
            f'<circle cx="{ux:.1f}" cy="{uy:.1f}" r="2.6" class="spark-dot"/></svg>')


def _data_it(valore) -> str:
    try:
        d = pd.to_datetime(valore, errors='coerce')
    except Exception:
        d = pd.NaT
    return '' if pd.isna(d) else d.strftime('%d/%m/%Y')


def doc_card(r: dict, estratto: int = 0) -> str:
    """Scheda di un documento. `r` usa le colonne della vista unificata
    (dati.carica_dati_unificati): canale, sottofonte, data, titolo, url, temi,
    ambito_geografico, livello_allarme, allarme_motivo, entita, titolo_originale.
    La ricerca (app/cerca.py) aggiunge titolo_html, originale_html ed estratto_html,
    già sicuri e con le parole trovate evidenziate."""
    livello = pd.to_numeric(r.get('livello_allarme'), errors='coerce')
    alto = livello >= SOGLIA_IMPORTANTE
    sorgente = ' · '.join(x for x in [esc(r.get('canale')), esc(r.get('sottofonte'))] if x)
    titolo = r.get('titolo_html') or esc(r.get('titolo')) or '(senza titolo)'
    url = str(r.get('url') or '').strip()
    h4 = (f'<a href="{esc(url)}" target="_blank" rel="noopener">{titolo}</a>'
          if url.lower().startswith('http') else titolo)
    temi = [t for t in str(r.get('temi') or '').split('|') if t.strip()]
    chips = ''.join(f'<span class="chip">{esc(t)}</span>' for t in temi) or \
        '<span class="chip chip-vuoto">Nessun tema</span>'
    pills = ''
    if r.get('ambito_geografico'):
        pills += f'<span class="pill">{esc(r.get("ambito_geografico"))}</span>'
    motivo = str(r.get('allarme_motivo') or '')
    if pd.notna(livello):
        classe = ' p-alto' if alto else ' p-medio' if livello >= SOGLIA_RILEVANTE else ''
        pills += (f'<span class="pill{classe}">Urgenza {int(livello)}/5'
                  f'{" · " + esc(motivo) if motivo else ""}</span>')
    if r.get('manuale'):
        pills += '<span class="pill p-manuale">Inserito a mano</span>'
    originale = str(r.get('titolo_originale') or '')
    if originale and originale != str(r.get('titolo')):
        pills += '<span class="pill">Traduzione automatica</span>'
    ents = ''
    entita = r.get('entita') or []
    if entita:
        ents = '<div class="ents">' + ''.join(
            f'<span class="ent" title="{esc(cat)}">{esc(nome)}</span>' for nome, cat in entita[:4]) + '</div>'
    txt = f'<p class="doc-txt">{r["estratto_html"]}</p>' if r.get('estratto_html') else ''
    if estratto:
        testo = str(r.get('testo') or '').strip()
        if testo:
            txt = f'<p class="doc-txt">{esc(testo[:estratto])}{"…" if len(testo) > estratto else ""}</p>'
    piede = ''
    if originale and originale != str(r.get('titolo')):
        piede = f'Titolo originale: {r.get("originale_html") or esc(originale)}'
    return (f'<article class="doc{" doc-alto" if alto else ""}"><div class="doc-top">'
            f'<span class="doc-src">{sorgente}</span><time>{_data_it(r.get("data"))}</time></div>'
            f'<h4>{h4}</h4>{txt}<div class="doc-tags">{chips}{pills}</div>{ents}'
            f'<div class="doc-foot">{piede}</div>{_stesso_fatto(r.get("altre") or [])}</article>')


def _stesso_fatto(altre: list[dict]) -> str:
    if not altre:
        return ''
    voci = []
    for a in altre:
        url, titolo = str(a.get('url') or ''), esc(a.get('titolo'))
        if url.lower().startswith('http'):
            titolo = f'<a href="{esc(url)}" target="_blank" rel="noopener">{titolo}</a>'
        voci.append(f'<li>{titolo}<br>{esc(a.get("sottofonte") or a.get("fonte"))} · urgenza {int(a["livello"])}/5</li>')
    conta = "Un'altra notizia" if len(altre) == 1 else f'Altre {len(altre)} notizie'
    return f'<details class="doc-fatto"><summary>{conta} sullo stesso fatto</summary><ul>{"".join(voci)}</ul></details>'


def doc_cards(df: pd.DataFrame, n: int | None = 12, una_colonna: bool = False, estratto: int = 0,
              raggruppa: bool = False) -> str:
    """raggruppa: una sola scheda per fatto, al posto della sua notizia più recente."""
    if df.empty:
        return vuoto('Nessun documento con i filtri correnti.')
    if raggruppa and 'fatto' in df.columns:
        chiave = df['fatto'].where(df['fatto'] != '', df.index.astype(str))
        posto = pd.Series(range(len(df)), index=df.index).groupby(chiave).transform('min')
        df = (df.assign(_chiave=chiave, _posto=posto).sort_values(['_posto', 'ordine_fatto'])
              .drop_duplicates('_chiave'))
    righe = df.head(n) if n else df
    cls = 'docs docs-1' if una_colonna else 'docs'
    return f'<div class="{cls}">' + ''.join(doc_card(r, estratto) for r in righe.to_dict('records')) + '</div>'


def scheda_consultazione(r: dict, oggi: date | None) -> str:
    """Scheda di una consultazione aperta (app/consultazioni.py). Senza `oggi` (export) non dice i giorni rimasti."""
    giorni = (r['scadenza'] - oggi).days if oggi else None
    vicina = giorni is not None and giorni <= 7
    chips = ''.join(f'<span class="chip">{esc(t)}</span>' for t in str(r['temi'] or '').split('|') if t)
    pills = ''
    if giorni is not None:
        resta = 'Ultimo giorno' if giorni == 0 else 'Manca 1 giorno' if giorni == 1 else f'Mancano {giorni} giorni'
        pills += f'<span class="pill{" p-alto" if vicina else " p-medio" if giorni <= 30 else ""}">{resta}</span>'
    pills += ('<span class="pill">Data indicata dalla fonte</span>' if r['origine'] == 'fonte'
              else '<span class="pill">Data letta nel testo, da verificare</span>')
    nota_html = f'<p class="doc-txt">{esc(r["nota"])}</p>' if r['nota'] else ''
    return (f'<article class="doc{" doc-alto" if vicina else ""}"><div class="doc-top">'
            f'<span class="doc-src">{esc(r["ente"])}</span><time>Scade il {_data_it(r["scadenza"])}</time></div>'
            f'<h4>{esc(r["titolo"])}</h4>{nota_html}<div class="doc-tags">{chips}{pills}</div>'
            f'<a class="partecipa" href="{esc(r["url"])}" target="_blank" rel="noopener" '
            f'aria-label="Partecipa: {esc(r["titolo"])}">Partecipa</a></article>')


def testata_persona(p: dict, riepilogo: str) -> str:
    return (f'<div class="persona"><h3><a href="{esc(p["pagina"])}" target="_blank" rel="noopener">{esc(p["nome"])}</a></h3>'
            f'<p>{esc(p["ruolo"])}.</p><p class="nota">{esc(p["motivo"])}. {esc(riepilogo)}</p></div>')


def _quando_notizia(giorni: int) -> str:
    n = '1 giorno' if abs(giorni) == 1 else f'{abs(giorni)} giorni'
    return f'Notizia uscita {n} dopo' if giorni > 0 else f'Notizia già uscita {n} prima' if giorni else 'Notizia uscita lo stesso giorno'


def scheda_segnale(r: dict) -> str:
    """Un post o un articolo di data/utils/segnali.csv, nella lingua originale. Mai un'urgenza."""
    post = r['tipo_contenuto'] == 'bluesky'
    titolo = r['titolo_originale'] or r['titolo']
    seguito = (r['testo_originale'] or r['testo_completo']).removeprefix(titolo).strip()
    if post:
        corpo = f'<p class="segnale-testo">{esc(titolo)}</p>'
        if seguito:
            corpo += f'<p class="doc-txt">Articolo citato: {esc(seguito)}</p>'
    else:
        corpo = f'<h4>{esc(titolo)}</h4>' + (f'<p class="doc-txt">{esc(seguito[:300])}{"…" if len(seguito) > 300 else ""}</p>' if seguito else '')
    if r['titolo_originale']:
        corpo += (f'<details class="doc-fatto"><summary>Traduzione automatica</summary><p>{esc(r["testo_completo"][:600])}</p></details>')
    chips = ''.join(f'<span class="chip">{esc(t)}</span>' for t in r['temi_rilevati'].split('|') if t)
    collegata = ''
    if r['notizie']:
        n = r['notizie'][0]
        collegata = (f'<p class="doc-txt"><strong>{_quando_notizia(n["giorni"])}:</strong> <a href="{esc(n["url"])}" target="_blank" '
                     f'rel="noopener">{esc(n["titolo"])}</a> ({esc(n["fonte"])}). Abbinamento automatico, può sbagliare.</p>')
    link = f'<a href="{esc(r["url"])}" target="_blank" rel="noopener">{"Apri il post" if post else "Apri l’articolo"}</a>'
    if r['link_citato'].lower().startswith('http'):
        link += f' · <a href="{esc(r["link_citato"])}" target="_blank" rel="noopener">Articolo citato</a>'
    return (f'<article class="doc"><div class="doc-top"><span class="doc-src">Non verificato</span>'
            f'<time>{_data_it(r["data"])}</time></div>{corpo}{collegata}<div class="doc-tags">{chips}</div>'
            f'<div class="doc-foot">{link}</div></article>')


def mappa_ricerca_js() -> str:
    return _asset('mappa_ricerca.js')


def mappa_ricerca_css() -> str:
    return _asset('mappa_ricerca.css')


def mappa_radar_js() -> str:
    return _asset('mappa_radar.js')


def mappa_radar_css() -> str:
    return _asset('mappa_radar.css')


def mappa_statica(chiave: str, js: str, avvio: str, dati_mappa: dict, css: str) -> str:
    """Mappa per l'export: stesso codice della dashboard. `avvio`: chiamata JS con `radice` e `dati`."""
    d = json.dumps({**dati_mappa, 'css': css}, ensure_ascii=False).replace('</', '<\\/')
    return (f'<div id="mappa-{chiave}"></div><script>(function(){{{js}\nvar dati={d};'
            f"var radice=document.getElementById('mappa-{chiave}').attachShadow({{mode:'open'}});{avvio}}})();</script>")


def tabella_dati(df: pd.DataFrame, formati: dict | None = None, scroll: bool = True) -> str:
    """Tabella HTML semplice per l'export (equivalente di st.dataframe).
    formati: colonna -> 'data' | 'dataora' | 'pct' | 'int' | 'link'."""
    formati = formati or {}
    if df.empty:
        return vuoto('Nessun dato.')
    testa = ''.join(f'<th>{esc(c)}</th>' for c in df.columns)
    righe = []
    for riga in df.itertuples(index=False):
        celle = []
        for col, val in zip(df.columns, riga):
            f = formati.get(col)
            if f == 'data':
                celle.append(f'<td>{_data_it(val)}</td>')
            elif f == 'dataora':
                d = pd.to_datetime(val, errors='coerce')
                celle.append(f'<td>{"" if pd.isna(d) else d.strftime("%d/%m/%Y %H:%M")}</td>')
            elif f == 'link':
                ok = str(val).lower().startswith('http')
                celle.append(f'<td><a href="{esc(val)}" target="_blank" rel="noopener">Apri</a></td>' if ok else '<td></td>')
            elif f == 'pct':
                v = pd.to_numeric(val, errors='coerce')
                celle.append(f'<td class="num">{"" if pd.isna(v) else f"{v * 100:.0f}%"}</td>')
            elif isinstance(val, (int, float)) and not isinstance(val, bool):
                celle.append(f'<td class="num">{"" if pd.isna(val) else (fmt_int(val) if float(val).is_integer() else f"{val:.2f}")}</td>')
            else:
                celle.append(f'<td>{esc(val)}</td>')
        righe.append(f'<tr>{"".join(celle)}</tr>')
    cls = 'tbl-wrap tbl-scroll' if scroll else 'tbl-wrap'
    return (f'<div class="{cls}"><table class="dati"><thead><tr>{testa}</tr></thead>'
            f'<tbody>{"".join(righe)}</tbody></table></div>')
