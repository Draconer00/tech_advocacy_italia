// Mappa ONG - articoli: usata dalla dashboard (con modifiche) e dall'export HTML (sola lettura).
// dati: {ong: [nome], articoli: [{url, titolo, rivista, data, autori, riassunto, temi, legami}], css}
// legame: {ong, cita, affine: {titolo, url, tema, somiglianza} | null, stato: '' | 'confermato' | 'rimosso'}
// invia: funzione che riceve {url, ong, stato} o {url, ong, verso}; null = sola lettura.
function mappaRicerca(radice, dati, invia) {
  const SVG = 'http://www.w3.org/2000/svg';
  const ICONA = {
    ong: 'M8 8a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm-6 6c0-3 2.7-5 6-5s6 2 6 5Z',
    articolo: 'M4 1h6l3 3v11H4Zm2 6v1h5V7Zm0 3v1h5v-1Z',
  };
  const TESTA = 44, PASSO = 26, SPAZIO = 16;
  const crea = (tag, classe, testo) => {
    const e = document.createElement(tag);
    if (classe) e.className = classe;
    if (testo !== undefined) e.textContent = testo;
    return e;
  };
  const link = (url, testo) => {
    if (!/^https?:\/\//i.test(url || '')) return crea('span', '', testo);
    const a = crea('a', '', testo);
    a.href = url; a.target = '_blank'; a.rel = 'noopener';
    return a;
  };
  const virgola = n => String(n).replace('.', ',');
  const breve = l => (l.stato === 'confermato' ? '✓ ' : '') + (l.cita && l.affine ? 'nominata · ' + virgola(l.affine.somiglianza)
    : l.affine ? 'affine ' + virgola(l.affine.somiglianza) : l.cita ? 'nominata' : 'scelta da noi');
  const vivi = a => a.legami.filter(l => l.stato !== 'rimosso');

  if (radice._stacca) radice._stacca();
  radice.replaceChildren();
  radice.append(crea('style', '', dati.css));
  const mappa = crea('div', 'mappa' + (invia ? ' attiva' : ''));
  const barra = crea('div', 'barra');
  for (const [cls, testo] of [['prop', 'proposta del radar'], ['ok', 'legame confermato da noi']]) {
    const v = crea('span'), s = document.createElementNS(SVG, 'svg'), p = document.createElementNS(SVG, 'path');
    s.setAttribute('width', 34); s.setAttribute('height', 8);
    p.setAttribute('d', 'M0 4H34'); p.setAttribute('class', cls);
    s.append(p); v.append(s, testo); barra.append(v);
  }
  barra.append(crea('span', '', invia
    ? 'Clicca un legame per confermarlo, toglierlo o spostarlo. Trascina da un pallino all\'altro per crearne uno.'
    : 'Clicca un articolo o un legame per i dettagli.'));
  const scorri = crea('div', 'scorri'), tela = crea('div', 'tela');
  scorri.append(tela); mappa.append(barra, scorri); radice.append(mappa);

  let scheda = null, larghezza = 0, geo = null;
  const manda = azione => { chiudi(); mappa.classList.add('attesa'); invia(azione); };
  const chiudi = () => { if (scheda) scheda.remove(); scheda = null; accendi(null); };

  // Evidenzia solo le linee che soddisfano il filtro (null = tutte).
  function accendi(filtro) {
    const nodi = new Set();
    for (const l of geo.linee) {
      const si = !filtro || filtro(l);
      if (si) { nodi.add('o' + l.ong); nodi.add('a' + l.i); }
      l.path.classList.toggle('spento', !si);
      l.etichetta.classList.toggle('spento', !si);
    }
    for (const [id, n] of geo.nodi) n.classList.toggle('spento', !!filtro && !nodi.has(id));
  }
  const ascolta = (el, filtro) => {
    el.addEventListener('mouseenter', () => { if (!scheda) accendi(filtro); });
    el.addEventListener('mouseleave', () => { if (!scheda) accendi(null); });
  };

  function disegna() {
    const W = Math.max(720, scorri.clientWidth);
    tela.replaceChildren(); scheda = null;
    const largO = Math.round(W * .235), largA = Math.round(W * .39), xo = 20, xa = W - largA - 24;

    // Articoli: altezza in base al numero di legami, ognuno con il suo punto di arrivo.
    let y = TESTA;
    const pos = dati.articoli.map(a => {
      const h = Math.max(64, vivi(a).length * PASSO + 10), p = {y, h};
      y += h + SPAZIO;
      return p;
    });
    const H = Math.max(y, TESTA + dati.ong.length * 46) + 8;
    tela.style.height = H + 'px';

    // ONG: quelle con legami stanno all'altezza dei loro articoli, le altre riempiono i posti liberi.
    const passo = (H - TESTA - 8) / dati.ong.length, posti = Array(dati.ong.length).fill(null);
    const medie = new Map();
    dati.articoli.forEach((a, i) => a.legami.forEach(l => {
      if (!medie.has(l.ong)) medie.set(l.ong, []);
      medie.get(l.ong).push(pos[i].y + pos[i].h / 2);
    }));
    const media = v => v.reduce((s, x) => s + x, 0) / v.length;
    const legate = [...medie].map(([o, v]) => [o, media(v)]).filter(([o]) => dati.ong.includes(o)).sort((a, b) => a[1] - b[1]);
    let minimo = 0;
    legate.forEach(([o, m], k) => {
      const ultimo = posti.length - (legate.length - k);
      const q = Math.min(ultimo, Math.max(minimo, Math.round((m - TESTA) / passo - .5)));
      posti[q] = o; minimo = q + 1;
    });
    const resto = dati.ong.filter(o => !medie.has(o));
    const yo = new Map();
    posti.forEach((o, q) => yo.set(o ?? resto.shift(), TESTA + passo * (q + .5)));

    const svg = document.createElementNS(SVG, 'svg');
    svg.setAttribute('width', W); svg.setAttribute('height', H);
    svg.innerHTML = '<defs>' + [['f', '#0c1c2e'], ['fok', '#1a7040']].map(([id, c]) =>
      `<marker id="${id}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="9" markerHeight="9" markerUnits="userSpaceOnUse" orient="auto"><path d="M0 0L10 5L0 10L3 5Z" style="fill:${c};stroke:none"/></marker>`).join('') + '</defs>';
    tela.append(svg);
    const t1 = crea('div', 'testa', 'ONG monitorate'), t2 = crea('div', 'testa', 'Articoli più rilevanti');
    t1.style.left = xo + 'px'; t2.style.left = xa + 'px'; tela.append(t1, t2);
    geo = {linee: [], nodi: new Map(), pos, yo, xo, xa, largO, largA, svg};

    // Linee ad angolo, con un canale verticale per ogni ONG.
    const usate = [...yo].filter(([o]) => dati.articoli.some(a => vivi(a).some(l => l.ong === o)))
      .sort((a, b) => a[1] - b[1]).map(([o]) => o);
    const x1 = xo + largO, canale = o => x1 + 22 + usate.indexOf(o) * Math.min(16, 110 / Math.max(1, usate.length));
    dati.articoli.forEach((a, i) => {
      const legami = vivi(a).sort((p, q) => (yo.get(p.ong) ?? 0) - (yo.get(q.ong) ?? 0));
      legami.forEach((l, k) => {
        if (!yo.has(l.ong)) return;
        const da = yo.get(l.ong), a2 = pos[i].y + pos[i].h / 2 + (k - (legami.length - 1) / 2) * PASSO;
        const c = canale(l.ong), r = Math.min(10, Math.abs(a2 - da) / 2), v = a2 > da ? 1 : -1;
        const p = document.createElementNS(SVG, 'path'), ok = l.stato === 'confermato';
        p.setAttribute('d', r < 1 ? `M${x1} ${da}H${xa - 6}` :
          `M${x1} ${da}H${c - r}Q${c} ${da} ${c} ${da + v * r}V${a2 - v * r}Q${c} ${a2} ${c + r} ${a2}H${xa - 6}`);
        p.setAttribute('class', ok ? 'ok' : 'prop');
        p.setAttribute('marker-end', ok ? 'url(#fok)' : 'url(#f)');
        svg.append(p);
        const e = crea('button', 'etichetta' + (ok ? ' ok' : ''), breve(l));
        e.type = 'button'; e.title = `${l.ong} – ${a.titolo}`;
        e.setAttribute('aria-label', `Legame tra ${l.ong} e ${a.titolo}: ${breve(l)}`);
        e.style.top = a2 + 'px'; e.style.right = (W - xa + 18) + 'px';
        e.onclick = () => apri(i, l.ong, a2);
        const linea = {i, ong: l.ong, path: p, etichetta: e};
        geo.linee.push(linea); ascolta(e, x => x === linea); tela.append(e);
        porta(xa, a2, 'articolo', i);
      });
      if (!legami.length) porta(xa, pos[i].y + pos[i].h / 2, 'articolo', i);
      const n = nodo('articolo', a.titolo, [a.rivista, a.data].filter(Boolean).join(' · '), !legami.length);
      Object.assign(n.style, {left: xa + 'px', top: pos[i].y + 'px', width: largA + 'px', height: pos[i].h + 'px'});
      n.onclick = () => apri(i, null, pos[i].y + pos[i].h / 2);
      geo.nodi.set('a' + i, n); ascolta(n, x => x.i === i); tela.append(n);
    });
    for (const [o, yy] of yo) {
      const n = nodo('ong', o, '', !usate.includes(o)), h = Math.min(40, passo - 6);
      Object.assign(n.style, {left: xo + 'px', top: yy - h / 2 + 'px', width: largO + 'px', height: h + 'px'});
      n.onclick = () => { chiudi(); accendi(x => x.ong === o); };
      geo.nodi.set('o' + o, n); ascolta(n, x => x.ong === o); tela.append(n);
      porta(x1, yy, 'ong', o);
    }
    // I pallini stanno sopra i nodi.
    tela.append(...tela.querySelectorAll('.porta'));
  }

  function nodo(tipo, nome, sotto, libero) {
    const n = crea('button', 'nodo' + (libero ? ' libero' : '')), ic = crea('span', 'icona'), c = crea('span', 'corpo');
    n.type = 'button'; n.title = nome;
    ic.innerHTML = `<svg viewBox="0 0 16 16" aria-hidden="true"><path style="fill:#fff;stroke:none" d="${ICONA[tipo]}"/></svg>`;
    c.append(crea('span', 'nome', nome));
    if (sotto) c.append(crea('span', 'sotto', sotto));
    n.append(ic, c);
    return n;
  }

  function porta(x, y, tipo, id) {
    const p = crea('span', 'porta');
    p.style.left = x + 'px'; p.style.top = y + 'px';
    tela.append(p);
    if (!invia) return;
    p.addEventListener('pointerdown', ev => {
      ev.preventDefault(); chiudi(); p.setPointerCapture(ev.pointerId);
      const filo = document.createElementNS(SVG, 'path');
      filo.setAttribute('class', 'tiro'); geo.svg.append(filo);
      let sopra = null;
      const cerca = (mx, my) => {
        const dentro = (nx, ny, w, h) => mx >= nx - 14 && mx <= nx + w + 14 && my >= ny && my <= ny + h;
        if (tipo === 'ong') {
          const i = geo.pos.findIndex(q => dentro(geo.xa, q.y, geo.largA, q.h));
          return i < 0 ? null : 'a' + i;
        }
        const o = [...geo.yo].find(([, yy]) => dentro(geo.xo, yy - 20, geo.largO, 40));
        return o ? 'o' + o[0] : null;
      };
      p.onpointermove = m => {
        const r = tela.getBoundingClientRect(), mx = m.clientX - r.left, my = m.clientY - r.top;
        filo.setAttribute('d', `M${x} ${y}L${mx} ${my}`);
        if (sopra) geo.nodi.get(sopra).classList.remove('bersaglio');
        sopra = cerca(mx, my);
        if (sopra) geo.nodi.get(sopra).classList.add('bersaglio');
      };
      p.onpointerup = p.onpointercancel = u => {
        p.onpointermove = p.onpointerup = p.onpointercancel = null; filo.remove();
        if (sopra) geo.nodi.get(sopra).classList.remove('bersaglio');
        if (!sopra || u.type !== 'pointerup') return;
        const i = tipo === 'ong' ? +sopra.slice(1) : id, ong = tipo === 'ong' ? id : sopra.slice(1);
        const gia = dati.articoli[i].legami.find(l => l.ong === ong);
        if (gia && gia.stato !== 'rimosso') return apri(i, ong, geo.pos[i].y);
        manda({url: dati.articoli[i].url, ong, stato: 'confermato'});
      };
    });
  }

  function scelta(testo, a, azione) {
    const s = crea('select'); s.setAttribute('aria-label', testo);
    s.append(new Option(testo, ''));
    const presenti = new Set(vivi(a).map(l => l.ong));
    dati.ong.filter(o => !presenti.has(o)).forEach(o => s.append(new Option(o, o)));
    s.onchange = () => { if (s.value) manda(azione(s.value)); };
    return s;
  }

  function apri(i, ong, y) {
    chiudi();
    const a = dati.articoli[i];
    accendi(ong ? x => x.i === i && x.ong === ong : x => x.i === i);
    scheda = crea('div', 'scheda'); scheda.setAttribute('role', 'dialog'); scheda.setAttribute('aria-label', a.titolo);
    const x = crea('button', 'chiudi', '×'); x.type = 'button'; x.setAttribute('aria-label', 'Chiudi'); x.onclick = chiudi;
    const h = crea('h4'); h.append(link(a.url, a.titolo));
    scheda.append(x, h, crea('div', 'sotto', [a.autori, a.rivista, a.data].filter(Boolean).join(' · ')));
    if (a.temi) scheda.append(crea('div', 'sotto', 'Temi: ' + a.temi));
    for (const l of a.legami.filter(l => !ong || l.ong === ong)) {
      const via = l.stato === 'rimosso', ok = l.stato === 'confermato';
      if (via && !invia) continue;
      const d = crea('div', 'legame' + (ok ? ' ok' : via ? ' no' : '')), t = crea('div');
      t.append(crea('strong', '', l.ong), via ? ' – legame tolto da noi' : ok ? ' – confermato da noi' : ' – proposta del radar');
      d.append(t);
      if (l.cita) d.append(crea('div', '', 'Il nome risulta nel testo completo (frase non verificata).'));
      if (l.affine) {
        const m = crea('div');
        m.append('Affine a ', link(l.affine.url, l.affine.titolo), ` (${l.affine.tema}, somiglianza ${virgola(l.affine.somiglianza)}).`);
        d.append(m);
      }
      if (invia) {
        const c = crea('div', 'comandi');
        const b = (testo, stato, cls) => {
          const k = crea('button', cls, testo); k.type = 'button';
          k.onclick = () => manda({url: a.url, ong: l.ong, stato}); c.append(k);
        };
        if (via) b('Ripristina', l.cita || l.affine ? '' : 'confermato', '');
        else {
          if (!ok) b('Conferma', 'confermato', 'primo');
          else if (l.cita || l.affine) b('Annulla conferma', '', '');
          b('Togli', 'rimosso', 'via');
          c.append(scelta('Sposta su…', a, verso => ({url: a.url, ong: l.ong, verso})));
        }
        d.append(c);
      }
      scheda.append(d);
    }
    if (!ong) {
      if (invia) {
        const c = crea('div', 'comandi');
        c.append(scelta('Collega a un\'altra ONG…', a, o => ({url: a.url, ong: o, stato: 'confermato'})));
        scheda.append(c);
      }
      const d = crea('details'); d.append(crea('summary', '', 'Riassunto degli autori'), crea('p', '', a.riassunto));
      scheda.append(d);
    }
    scheda.onkeydown = e => { if (e.key === 'Escape') chiudi(); };
    tela.append(scheda);
    scheda.style.left = Math.max(8, geo.xa - 390 - 24) + 'px';
    scheda.style.top = Math.max(8, Math.min(y - 40, tela.offsetHeight - scheda.offsetHeight - 8)) + 'px';
    if (ong) scheda.style.left = Math.min(geo.xa + 12, tela.offsetWidth - 398) + 'px';
    x.focus({preventScroll: true});
  }
  tela.addEventListener('click', e => { if (e.target === tela) chiudi(); });

  // La scheda può essere nascosta al primo disegno: si ridisegna quando cambia la larghezza.
  const osserva = new ResizeObserver(() => {
    if (scorri.clientWidth && scorri.clientWidth !== larghezza) { larghezza = scorri.clientWidth; disegna(); }
  });
  osserva.observe(scorri);
  radice._stacca = () => osserva.disconnect();
  return radice._stacca;
}
