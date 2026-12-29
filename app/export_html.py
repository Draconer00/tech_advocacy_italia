"""
Export del Radar Diritti Digitali in un unico file HTML statico, da condividere
con i beta tester senza installare nulla.

Rende gli stessi blocchi della dashboard (app/viste.py) con lo stesso stile
(app/tema.py): stessa homepage, stesso menu, stessi grafici Plotly interattivi
(zoom, tooltip) e stesse mappe. I filtri sono fissati ai valori indicati in ogni scheda
e gli strumenti operatore (correzioni, inserimenti manuali) non sono inclusi.

Sola lettura: non modifica nessun dataset. Ogni export è un file nuovo con
data e ora nel nome, quindi gli export precedenti restano come archivio.

Uso:
    python app/export_html.py                 # file autonomo, funziona anche offline (~5 MB)
    python app/export_html.py --cdn           # plotly.js da CDN: file più leggero, serve internet
    python app/export_html.py --output percorso/file.html
    python app/export_html.py --sito cartella # versione pubblica: index.html + plotly.min.js, riscritti ogni volta
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime

CARTELLA_APP = os.path.dirname(os.path.abspath(__file__))
for _p in (CARTELLA_APP, os.path.abspath(os.path.join(CARTELLA_APP, '..'))):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pandas as pd  # noqa: E402
import plotly.offline  # noqa: E402

import consultazioni  # noqa: E402
import dati  # noqa: E402
import grafici  # noqa: E402
import tema  # noqa: E402
import viste as V  # noqa: E402
from nlp.allarme import SOGLIA_RILEVANTE  # noqa: E402
from scrapers.scraper_ong import PROFILI_ONG  # noqa: E402
from utils.legami_ricerca import carica_revisioni  # noqa: E402

CARTELLA_EXPORT = os.path.join(dati.CARTELLA_ROOT, 'export')

# Layout della pagina: menu, sezioni, pannelli ed expander come nella dashboard.
CSS_PAGINA = """
html{background:#fff;color-scheme:light}
body{margin:0;background:#fff}
.wrap{padding:0 clamp(16px,3.4vw,64px) 24px}
.stack{display:flex;flex-direction:column;gap:1.25rem;min-width:0}
.rd .panel{border-top:1px solid var(--ink);padding:16px 0 20px;display:flex;flex-direction:column;gap:1rem;min-width:0}
.rd .panel-filtri{background:var(--soft);border:0;border-radius:16px;padding:16px 20px}
.rd .cols{display:grid;gap:2rem;align-items:start}
.rd .cols>.stack{min-width:0}
.rd details.det{background:#fff;border:1px solid var(--line);border-radius:12px}
.rd details.det>summary{cursor:pointer;padding:14px 18px;font-weight:500;list-style:none;display:flex;gap:12px;align-items:center}
.rd details.det>summary::-webkit-details-marker{display:none}
.rd details.det>summary::before{content:"";width:8px;height:8px;border-right:2px solid var(--muted);border-bottom:2px solid var(--muted);transform:rotate(-45deg);transition:transform .15s}
.rd details.det[open]>summary::before{transform:rotate(45deg)}
.rd details.det>.stack{padding:0 18px 18px}
.rd .barra{position:sticky;top:0;z-index:20;background:#fff;border-bottom:1px solid var(--ink);margin:0 calc(-1*clamp(16px,3.4vw,64px));
  padding:8px clamp(16px,3.4vw,64px);display:flex;align-items:center;gap:8px 24px}
.rd .marchio{font-family:var(--f-display);font-weight:700;font-size:1.15rem;color:var(--ink);text-decoration:none;white-space:nowrap}
.rd .barra nav{display:flex;flex-wrap:wrap;gap:2px;margin-left:auto}
.rd .barra nav a{color:var(--ink);text-decoration:none;font-size:.95rem;font-weight:500;padding:8px 12px;border-radius:20px}
.rd .barra nav a:hover{background:var(--accent-soft)}
.rd .barra nav a[aria-current]{background:var(--ink);color:#fff}
.rd .apri{display:none;margin-left:auto;min-height:44px;padding:0 18px;border:1.5px solid var(--ink);border-radius:22px;background:#fff;color:var(--ink);font:600 1rem var(--f-body)}
.rd .scheda{padding-top:8px}
.rd .scheda[hidden]{display:none}
.rd .elenco{border-top:1px solid var(--ink)}
.rd .elenco a{display:grid;grid-template-columns:4rem minmax(0,1.1fr) minmax(0,1fr);gap:0 20px;align-items:center;color:var(--ink);text-decoration:none;
  border-bottom:1px solid var(--line);padding:clamp(10px,1.3vw,20px) 0;transition:background .15s,padding .15s}
.rd .elenco strong{font-family:var(--f-display);font-size:clamp(1.6rem,3.6vw,3.3rem);line-height:1.05;letter-spacing:-.03em}
.rd .elenco a:hover,.rd .elenco a:focus-visible{background:var(--accent-soft);padding-left:16px;padding-right:16px}
.rd .elenco a:hover strong{color:var(--accent)}
.rd .sel{display:flex;flex-direction:column;gap:6px;max-width:480px}
.rd .sel label{font-size:.92rem;font-weight:500}
.rd .sel select{font:400 1rem var(--f-body);min-height:44px;padding:8px 12px;border:1px solid var(--line);border-radius:12px;background:#fff;color:var(--ink)}
.rd .plotly-graph-div{width:100%!important}
@media (max-width:1100px){
  .rd .apri{display:block}
  .rd .barra{flex-wrap:wrap}
  .rd .barra nav{display:none;width:100%;flex-direction:column;margin:0;padding:8px 0}
  .rd .barra.aperta nav{display:flex}
  .rd .barra nav a{font-size:1.15rem;padding:12px 16px}
}
@media (max-width:820px){
  .rd .cols{grid-template-columns:minmax(0,1fr)!important}
  .rd .elenco a{grid-template-columns:2.2rem minmax(0,1fr);gap:2px 8px}
  .rd .elenco a>:nth-child(3){grid-column:2}
}
"""

JS_PAGINA = """
(function(){
  var barra=document.querySelector('.barra'),voci=barra.querySelectorAll('nav a'),apri=barra.querySelector('.apri');
  function menu(on){barra.classList.toggle('aperta',on);apri.setAttribute('aria-expanded',on);}
  function mostra(){
    var h=location.hash.slice(1),id=document.getElementById('tab-'+h)?h:'inizio';
    voci.forEach(function(a){if(a.hash==='#'+id){a.setAttribute('aria-current','page');}else{a.removeAttribute('aria-current');}});
    document.querySelectorAll('.scheda').forEach(function(s){s.hidden=s.id!=='tab-'+id;});
    menu(false);window.scrollTo(0,0);window.dispatchEvent(new Event('resize'));
  }
  apri.addEventListener('click',function(){menu(!barra.classList.contains('aperta'));});
  document.querySelectorAll('select[data-sel]').forEach(function(s){
    s.addEventListener('change',function(){
      document.querySelectorAll('[data-grp="'+s.dataset.sel+'"]').forEach(function(g){g.hidden=g.dataset.opt!==s.value;});
    });
  });
  window.addEventListener('hashchange',mostra);
  mostra();
})();
"""


class Renderer:
    """Blocchi di app/viste.py -> HTML (controparte statica di dashboard.rendi)."""

    def __init__(self):
        self.n_selettori = 0

    def __call__(self, blocchi: list) -> str:
        return ''.join(self.blocco(b) for b in blocchi)

    def stack(self, blocchi: list, cls: str = 'stack') -> str:
        return f'<div class="{cls}">{self(blocchi)}</div>'

    def blocco(self, b) -> str:
        if isinstance(b, V.Html):
            return b.html
        if isinstance(b, V.Grafico):
            altezza = b.fig.layout.height or grafici.ALTEZZA
            return b.fig.to_html(full_html=False, include_plotlyjs=False, default_width='100%',
                                 default_height=f'{altezza}px',
                                 config={'displaylogo': False, 'responsive': True})
        if isinstance(b, V.Pannello):
            testa = tema.panel_head(b.titolo, b.sottotitolo) if b.titolo else ''
            nota = tema.nota(b.nota) if b.nota else ''
            cls = 'panel panel-filtri' if b.titolo == 'Filtri' else 'panel'
            return f'<div class="rd"><section class="{cls}">{testa}{self(b.blocchi)}{nota}</section></div>'
        if isinstance(b, V.Colonne):
            pesi = b.pesi or [1] * len(b.colonne)
            griglia = ' '.join(f'minmax(0,{p}fr)' for p in pesi)
            return (f'<div class="rd"><div class="cols" style="grid-template-columns:{griglia}">'
                    + ''.join(self.stack(c) for c in b.colonne) + '</div></div>')
        if isinstance(b, V.Dettagli):
            aperto = ' open' if b.aperto else ''
            return (f'<div class="rd"><details class="det"{aperto}><summary>{tema.esc(b.titolo)}</summary>'
                    f'{self.stack(b.blocchi)}</details></div>')
        if isinstance(b, V.Tabella):
            formati = {b.etichette.get(k, k): v for k, v in b.formati.items()}
            return tema.rd(tema.tabella_dati(b.df.rename(columns=b.etichette), formati))
        if isinstance(b, V.MappaRadar):
            return tema.mappa_statica(b.chiave, tema.mappa_radar_js(), 'mappaRadar(radice,dati);',
                                      b.dati, tema.mappa_radar_css())
        if isinstance(b, V.MappaRicerca):
            return tema.mappa_statica('ricerca', tema.mappa_ricerca_js(), 'mappaRicerca(radice,dati,null);',
                                      b.dati, tema.mappa_ricerca_css())
        if isinstance(b, V.Selettore):
            self.n_selettori += 1
            sid = f'sel{self.n_selettori}'
            opzioni = list(b.opzioni)
            sel = ''.join(f'<option value="{i}">{tema.esc(o)}</option>' for i, o in enumerate(opzioni))
            gruppi = ''.join(
                f'<div class="stack" data-grp="{sid}" data-opt="{i}"{"" if i == 0 else " hidden"}>'
                f'{self(b.opzioni[o])}</div>' for i, o in enumerate(opzioni))
            return (f'<div class="rd"><div class="sel"><label for="{sid}">{tema.esc(b.etichetta)}</label>'
                    f'<select id="{sid}" data-sel="{sid}">{sel}</select></div></div>{gruppi}')
        raise TypeError(f'Blocco non gestito: {type(b).__name__}')


def costruisci_schede(stamp: str, pubblico: bool = False) -> tuple[dict[str, list], pd.DataFrame]:
    """Stesse viste della dashboard, con i valori predefiniti dei filtri."""
    df_master = dati.prepara_master(dati.carica_dati_unificati())
    df_ong = dati.carica_dati_ong()
    schede: dict[str, list] = {}

    # 1. Panoramica
    nome_int, giorni = dati.INTERVALLI_HOME[dati.INTERVALLO_EXPORT]
    df_home = dati.filtra_master(df_master, giorni, allarme_min=SOGLIA_RILEVANTE)
    schede['home'] = [V.testata_home(), V.filtri_attivi([
        ('Intervallo', nome_int), ('Categorie, fonti e aree', 'tutte'), ('Urgenza minima', str(SOGLIA_RILEVANTE)),
    ])] + V.vista_home(df_home, None if pubblico else dati.carica_dati_raw_per_fonte())

    # Consultazioni: nella fotografia niente giorni rimasti, che invecchierebbero
    verifiche, oggi = consultazioni.carica_verifiche(), datetime.now().date()
    schede['consultazioni'] = [V.testata_consultazioni()] + V.vista_consultazioni(
        *consultazioni.elenco(verifiche, df_master, oggi), consultazioni.ultima_verifica(verifiche), oggi, statico=True)

    # 2. Campagne ONG
    ong_con_doc = set(df_ong['nome_organizzazione'].unique()) if not df_ong.empty else set()
    ong_tutte = sorted(ong_con_doc)
    schede['ong'] = ([V.testata_ong()] + V.avviso_ong_mancanti(sorted(set(PROFILI_ONG) - ong_con_doc))
                     + ([V.filtri_attivi([('Organizzazioni', 'tutte')])] if ong_tutte else [])
                     + V.vista_ong(dati.ong_come_unificato(df_ong, df_master), len(ong_tutte),
                                   estratto=ESTRATTO_PUBBLICO if pubblico else 500))

    # Ricerca
    df_ricerca = dati.carica_ricerca()
    if not df_ricerca.empty:
        df_ricerca = dati.filtra_ricerca(dati.applica_revisioni(df_ricerca, carica_revisioni()))
    schede['ricerca'] = [V.testata_ricerca()] + V.vista_ricerca(df_ricerca)

    schede['segnali'] = [V.testata_segnali()] + V.vista_segnali(dati.carica_segnali(), dati.carica_persone_segnali(), oggi)

    # 3. Geografia
    ordine_tipi = df_master['tipo'].value_counts().index.tolist()
    schede['geografia'] = [V.testata_geo(), V.filtri_attivi([('Tipo di contenuto', 'tutti'),
                                                             ('Area geografica', 'tutte')])] \
        + V.vista_geo(df_master, ordine_tipi)

    # 4. Network
    if df_ong.empty:
        schede['network'] = [V.testata_network(), V.Html(tema.rd(tema.callout('Nessun dato ONG disponibile.', 'warn')))]
    else:
        G = dati.costruisci_grafo(dati.ong_come_unificato(df_ong, df_master), df_master, dati.correzioni_ong_manuali())
        schede['network'] = [V.testata_network()] + V.vista_network(grafici.mappa_rete(G), dati.statistiche_grafo(G))

    # 5. Posizionamento
    if df_ong.empty:
        schede['posizionamento'] = [V.testata_posizionamento()]
    else:
        schede['posizionamento'] = [V.testata_posizionamento()] + V.vista_posizionamento(*dati.prepara_posizionamento(df_ong))

    # 6. Temi nel tempo
    df_temp = dati.carica_dati_per_analisi_temporale()
    nome_per, giorni_per = dati.INTERVALLI_TEMPO[0]
    livello = dati.LIVELLI_TEMI[0]
    blocchi = [V.testata_tempo()]
    if not df_temp.empty:
        df_per = dati.filtra_periodo(df_temp, giorni_per)
        registro = dati.carica_registro()
        attivi = registro[registro['stato'] == 'attivo']
        blocchi += [V.filtri_attivi([('Periodo di analisi', nome_per)])]
        blocchi += V.vista_tempo_a(df_per, df_temp['fonte'].value_counts().index.tolist(),
                                   dati.sanzioni_mensili(df_per))
        blocchi += [V.filtri_attivi([('Livello dei temi', livello)])]
        blocchi += V.vista_tempo_b(dati.conteggio_temi_mensile(df_per, dati.temi_ammessi(livello, registro)),
                                   livello, attivi[attivi['padre'] != ''])
    schede['tempo'] = blocchi

    # 7. Topic emergenti
    df_topic, df_trend = dati.carica_topic_emergenti()
    blocchi = [V.testata_topic()] + V.vista_topic(df_topic, df_trend)
    if not df_topic.empty and not df_trend.empty:
        scelti = df_topic.nlargest(5, 'dimensione')['topic_id'].astype(int).tolist()
        blocchi += [V.filtri_attivi([('Topic a confronto', 'i 5 più grandi')])]
        blocchi += V.vista_topic_trend(df_topic, df_trend, scelti)
    schede['topic'] = blocchi + V.vista_registro(dati.carica_registro())

    # 8. Metodo
    schede['metodo'] = V.vista_metodo(df_master, stamp, statico=True, scarti=dati.carica_scarti(), pubblico=pubblico)
    schede['privacy'] = V.vista_privacy()
    return schede, df_master


# La ricerca ha bisogno della dashboard: nella fotografia statica non c'è.
SEZIONI = [s for s in tema.SEZIONI if s[0] != 'cerca']
# Nel sito pubblico niente post di persone non verificati, né argomenti ancora sperimentali.
FUORI_DAL_SITO = {'segnali', 'topic'}
ESTRATTO_PUBBLICO = 200
# Il browser stesso blocca ogni richiesta verso altri siti.
CSP_SITO = ("default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'unsafe-inline'; font-src data:; "
            "img-src 'self' data: blob:; base-uri 'none'; form-action 'none'")


def genera_pagina(cdn: bool = False, pubblico: bool = False) -> str:
    sezioni_menu = [s for s in SEZIONI if not (pubblico and s[0] in FUORI_DAL_SITO)]
    ora = datetime.now()
    agg = dati.data_aggiornamento()
    stamp = (f'Aggiornato il {agg or ora:%d/%m/%Y}' if pubblico else f"Fotografia del {ora:%d/%m/%Y %H:%M}"
             + (f" · dati al {agg:%d/%m/%Y %H:%M}" if agg else ''))
    schede, df_master = costruisci_schede(stamp, pubblico)
    if pubblico and df_master.empty:
        raise SystemExit('Nessun documento analizzato: il sito non viene riscritto vuoto.')
    r = Renderer()

    elenco = ''.join(f'<a href="#{sid}"><span class="stamp">{n:02d}</span><strong>{tema.esc(nome)}</strong>'
                     f'<span>{tema.esc(descrizione)}</span></a>'
                     for n, (sid, nome, _, descrizione) in enumerate(sezioni_menu[1:], 1))
    schede['inizio'] = [V.testata_inizio(df_master, stamp), V.Html(f'<nav class="elenco" aria-label="Indice">{elenco}</nav>')]
    nav = ''.join(f'<a href="#{sid}">{tema.esc(nome)}</a>' for sid, nome, _, _ in sezioni_menu)
    extra = [('privacy', 'Privacy e contatti', '', '')] if pubblico else []
    sezioni = ''.join(f'<section class="scheda stack" id="tab-{sid}" aria-label="{tema.esc(nome)}">{r(schede[sid])}</section>'
                      for sid, nome, _, _ in sezioni_menu + extra)
    if pubblico:
        plotly_js = '<script src="plotly.min.js"></script>'
    elif cdn:
        plotly_js = f'<script src="https://cdn.plot.ly/plotly-{plotly.offline.get_plotlyjs_version()}.min.js" charset="utf-8"></script>'
    else:
        plotly_js = f'<script type="text/javascript">{plotly.offline.get_plotlyjs()}</script>'

    # In prova il sito resta fuori dai motori di ricerca.
    meta = (f'<meta http-equiv="Content-Security-Policy" content="{CSP_SITO}">\n<meta name="referrer" content="no-referrer">\n'
            f'<meta name="robots" content="noindex">\n<meta name="description" content="{tema.esc(tema.LEDE)}">\n') if pubblico else ''
    return f"""<!doctype html>
<html lang="it">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{tema.esc(tema.TITOLO)}</title>
{meta}<style>{tema.css_font()}{tema.css_componenti()}{CSS_PAGINA}</style>
{plotly_js}
</head>
<body>
<div class="wrap rd">
<header class="barra"><a class="marchio" href="#inizio">{tema.esc(tema.TITOLO)}</a>
<button type="button" class="apri" aria-expanded="false">Menu</button><nav aria-label="Sezioni">{nav}</nav></header>
<main>{sezioni}</main>
{tema.piede(stamp, privacy=pubblico)}
</div>
<script>{JS_PAGINA}</script>
</body>
</html>
"""


def scrivi_sito(cartella: str) -> str:
    """Il sito è una copia rigenerabile dei dati, quindi si riscrive (gli export con data invece mai)."""
    pagina = genera_pagina(pubblico=True)
    os.makedirs(cartella, exist_ok=True)
    for nome, testo in (('index.html', pagina), ('plotly.min.js', plotly.offline.get_plotlyjs())):
        with open(os.path.join(cartella, nome), 'w', encoding='utf-8') as f:
            f.write(testo)
    return os.path.join(cartella, 'index.html')


def _percorso_libero(percorso: str) -> str:
    """Non sovrascrive mai un export esistente: aggiunge un suffisso numerico."""
    base, ext = os.path.splitext(percorso)
    n, candidato = 1, percorso
    while os.path.exists(candidato):
        n += 1
        candidato = f'{base}_{n}{ext}'
    return candidato


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    p.add_argument('--output', help='percorso del file HTML (default: export/radar_diritti_digitali_<data>.html)')
    p.add_argument('--cdn', action='store_true', help='carica plotly.js da CDN invece di includerlo')
    p.add_argument('--sito', metavar='CARTELLA', help='scrive la versione pubblica del sito nella cartella')
    args = p.parse_args()
    if args.sito:
        percorso = scrivi_sito(os.path.abspath(args.sito))
        print(f'Sito scritto: {percorso} ({os.path.getsize(percorso) / 1_048_576:.1f} MB)')
        return

    percorso = args.output or os.path.join(
        CARTELLA_EXPORT, f'radar_diritti_digitali_{datetime.now():%Y%m%d_%H%M}.html')
    percorso = _percorso_libero(os.path.abspath(percorso))
    os.makedirs(os.path.dirname(percorso), exist_ok=True)
    pagina = genera_pagina(cdn=args.cdn)
    with open(percorso, 'w', encoding='utf-8') as f:
        f.write(pagina)
    print(f'Export scritto: {percorso} ({os.path.getsize(percorso) / 1_048_576:.1f} MB)')


if __name__ == '__main__':
    main()
