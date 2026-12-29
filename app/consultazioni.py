"""
"Si può ancora intervenire": consultazioni europee aperte, con la scadenza.

Due origini, sempre dichiarate:
  fonte  data e stato del portale "Di' la tua" della Commissione. A ogni giro lo scraper
         registra tutte le consultazioni aperte (consultazioni_verifiche_sample.csv):
         dal confronto tra i giri si ricavano proroghe e chiusure prima del termine
  testo  data scritta in una notizia della Commissione (DG Connect), letta con una regola
"""
import os
import re
from datetime import date

import pandas as pd

import dati

VERIFICHE = os.path.join(dati.CARTELLA_RAW, 'consultazioni_verifiche_sample.csv')
FONTE_TESTO = 'Commissione Europea DG Connect'
GIORNI_CHIUSE = 30
COLONNE = ['url', 'titolo', 'ente', 'temi', 'scadenza', 'origine', 'stato', 'nota']
APERTA, SCADUTA, RITIRATA = 'aperta', 'scaduta', 'chiusa prima del termine'

_MESI = {m: n for n, m in enumerate(('january', 'february', 'march', 'april', 'may', 'june', 'july', 'august',
                                     'september', 'october', 'november', 'december'), 1)}
# La frase deve parlare di una partecipazione aperta: "by 17 November 2027" da solo può essere un obbligo di legge.
_RE_SCADENZA = re.compile(
    r"\b(?:consultation|feedback|survey|call for evidence|contributions?|responding|respond)\b[^.\n]{0,80}?"
    r"\b(?:until|by|before|is)\s+(?:\w+day,?\s+)?(\d{1,2})(?:st|nd|rd|th)?\s+(" + "|".join(_MESI) + r")\b(?:\s+(\d{4}))?", re.I)
_RE_CONSULTAZIONE = re.compile(r"\b(?:consultation|feedback|survey|call for evidence)\b", re.I)
_RE_PREFISSO = re.compile(r"^Consultazione UE fino al \d{2}/\d{2}/\d{4}: ")


def carica_verifiche() -> pd.DataFrame:
    if not os.path.exists(VERIFICHE):
        return pd.DataFrame(columns=['url', 'titolo', 'scadenza', 'data_verifica'])
    return pd.read_csv(VERIFICHE, dtype=str, keep_default_na=False)


def ultima_verifica(verifiche: pd.DataFrame) -> date | None:
    return None if verifiche.empty else date.fromisoformat(verifiche['data_verifica'].max()[:10])


def stato_portale(verifiche: pd.DataFrame, oggi: date) -> pd.DataFrame:
    """Una riga per consultazione: ultima scadenza nota, stato, giorno di chiusura e nota."""
    giri = sorted(verifiche['data_verifica'].unique())
    righe = []
    for url, g in verifiche.sort_values('data_verifica', kind='stable').groupby('url', sort=False):
        ultima = g.iloc[-1]
        scadenza = date.fromisoformat(ultima['scadenza'])
        assente = next((x for x in giri if x > ultima['data_verifica']), None)
        stato, chiusa, nota = (APERTA if scadenza >= oggi else SCADUTA), scadenza, ''
        if assente and date.fromisoformat(assente[:10]) <= scadenza:
            stato, chiusa = RITIRATA, date.fromisoformat(assente[:10])
            nota = f'Non risulta più aperta sul portale dal {chiusa:%d/%m/%Y}, prima della scadenza indicata'
        elif precedenti := [s for s in g['scadenza'].unique() if s != ultima['scadenza']]:
            nota = f'Scadenza cambiata: prima era il {date.fromisoformat(precedenti[-1]):%d/%m/%Y}'
        righe.append({'url': url, 'titolo': ultima['titolo'], 'scadenza': scadenza, 'stato': stato,
                      'chiusa': chiusa, 'nota': nota})
    return pd.DataFrame(righe, columns=['url', 'titolo', 'scadenza', 'stato', 'chiusa', 'nota'])


def scadenza_nel_testo(testo: str, pubblicata: date) -> date | None:
    """Ultima data entro cui partecipare scritta nel testo, None se non c'è o è già passata alla pubblicazione."""
    trovate = []
    for giorno, mese, anno in _RE_SCADENZA.findall(testo):
        try:
            d = date(int(anno or pubblicata.year), _MESI[mese.lower()], int(giorno))
            if not anno and d < pubblicata:
                d = d.replace(year=d.year + 1)
        except ValueError:  # data impossibile, per esempio 31 giugno
            continue
        if d >= pubblicata:
            trovate.append(d)
    return max(trovate, default=None)


def _dal_testo(notizie: pd.DataFrame, oggi: date) -> pd.DataFrame:
    righe = []
    for r in notizie[notizie['sottofonte'] == FONTE_TESTO].itertuples():
        if pd.notna(r.data) and (d := scadenza_nel_testo(r.testo, r.data)):
            righe.append({'url': r.url, 'titolo': r.titolo, 'ente': 'Commissione europea', 'temi': r.temi, 'scadenza': d,
                          'origine': 'testo', 'stato': APERTA if d >= oggi else SCADUTA, 'chiusa': d, 'nota': '',
                          'diretta': bool(_RE_CONSULTAZIONE.search(r.titolo))})
    if not righe:
        return pd.DataFrame(columns=[*COLONNE, 'chiusa'])
    df = pd.DataFrame(righe)
    # Una notizia che cita la consultazione non si ripete accanto alla consultazione stessa.
    con_diretta = df.groupby('scadenza')['diretta'].transform('any')
    return df[df['diretta'] | ~con_diretta].drop(columns='diretta')


def elenco(verifiche: pd.DataFrame, notizie: pd.DataFrame, oggi: date) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """(aperte in tema, chiuse da poco in tema, altre aperte che il radar non considera in tema).
    `notizie` è la vista di dati.prepara_master: chi non c'è è stato scartato o non è in tema."""
    portale = stato_portale(verifiche, oggi)
    visibili = notizie.drop_duplicates('url').set_index('url')
    in_tema = portale['url'].isin(visibili.index)
    altre = portale[~in_tema & (portale['stato'] == APERTA)].sort_values('scadenza')
    portale = portale[in_tema].copy()
    portale['titolo'] = [_RE_PREFISSO.sub('', visibili.at[u, 'titolo']) for u in portale['url']]
    portale['temi'] = [visibili.at[u, 'temi'] for u in portale['url']]
    tutte = pd.concat([portale.assign(ente="Commissione europea · Di' la tua", origine='fonte'),
                       _dal_testo(notizie, oggi)], ignore_index=True)
    aperte = tutte[tutte['stato'] == APERTA].sort_values(['scadenza', 'titolo'])
    chiuse = tutte[tutte['stato'] != APERTA]
    chiuse = chiuse[chiuse['chiusa'].map(lambda d: (oggi - d).days <= GIORNI_CHIUSE).astype(bool)].sort_values('chiusa', ascending=False)
    return aperte.reset_index(drop=True), chiuse.reset_index(drop=True), altre.reset_index(drop=True)
