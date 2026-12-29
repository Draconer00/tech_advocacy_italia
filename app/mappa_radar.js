// Motore delle mappe Network e Posizionamento, comune a dashboard ed export HTML.
// dati: {firma, css, descrizione, assi: {sx,dx,su,giu}|null, riquadri: [largo, tablet, telefono] come [w,h] (senza assi), spostabili: bool,
//        nodi: [{nome, x, y, r, gruppo, testo, sotto, url, padre, giro, dist, margine: [x, y] (incertezza, con gli assi)}],
//        archi: [[i, j]], gruppi: {id: {colore, nome, forma: 'cerchio'|'pillola'|'punto'}}}
// x,y: posizione nello spazio della mappa; senza assi `posti` ne ha una per ogni riquadro. I nodi con un `padre` (le notizie) gli stanno attorno: angolo e distanza.
function mappaRadar(radice, dati) {
  if (radice._firma === dati.firma) return radice._stacca;
  if (radice._stacca) radice._stacca();
  const crea = (tag, classe, testo) => {
    const e = document.createElement(tag);
    if (classe) e.className = classe;
    if (testo !== undefined) e.textContent = testo;
    return e;
  };
  const guscio = crea('div', 'guscio'), tela = crea('canvas'), ctx = tela.getContext('2d');
  tela.tabIndex = 0;
  tela.setAttribute('role', 'img');
  tela.setAttribute('aria-label', dati.descrizione);
  const nota = crea('div', 'nota'); nota.hidden = true;
  guscio.append(tela, nota);
  radice.replaceChildren(crea('style', '', dati.css), guscio);

  const FERMO = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const FONT = '"IBM Plex Sans",system-ui,sans-serif';
  const INK = '#0c1c2e', MUTED = '#4d5c6c', LINE = '#d9e0e8';
  const nodi = dati.nodi.map((n, i) => ({...n, i, vicini: new Set(), posto: 0}));
  dati.archi.forEach(([a, b]) => { nodi[a].vicini.add(b); nodi[b].vicini.add(a); });
  const forma = n => dati.gruppi[n.gruppo].forma, colore = n => dati.gruppi[n.gruppo].colore;
  const punti = nodi.filter(n => forma(n) === 'punto');
  // Prima i nodi più collegati: sono quelli il cui nome serve di più a leggere la mappa.
  const grado = n => [...n.vicini].filter(i => forma(nodi[i]) !== 'punto').length;
  const nominati = nodi.filter(n => forma(n) !== 'punto').sort((a, b) => (grado(b) > 3) - (grado(a) > 3)
    || (forma(a) === 'pillola') - (forma(b) === 'pillola') || b.r - a.r);
  const PILLOLE = nominati.filter(n => forma(n) === 'pillola');

  let W = 0, H = 0, bx = 1, by = 1, s = 1, quadro = -1, stretta = false;
  const v = {k: 1, tx: 0, ty: 0};
  let meta = null, inerzia = null, sporco = false, sopra = null, scelto = null, sfuma = 0, etichette = [], kPosti = 0, txPosti = 0, tyPosti = 0, casa = v;

  // --- geometria ---------------------------------------------------------------
  const centro = n => {
    if (n.padre == null) return [n.x * bx * v.k, n.y * by * v.k];
    const p = nodi[n.padre], [x, y] = centro(p), d = raggio(p) + 5 + n.dist * s * v.k;
    return [x + Math.cos(n.giro) * d, y + Math.sin(n.giro) * d];
  };
  const schermo = n => { const [x, y] = centro(n); return [x + v.tx, y + v.ty]; };
  const raggio = n => forma(n) === 'punto' ? Math.max(2, n.r * s * Math.sqrt(v.k)) : Math.max(5, n.r * (stretta ? .6 : dati.assi ? 1 : .8) * Math.pow(v.k, .35));

  function adatta() {
    let x0, x1, y0, y1, mx = stretta ? 52 : 110, su = 84, giu = 56;
    if (dati.assi) {
      x0 = y0 = -1; x1 = y1 = 1;  // scala fissa: le posizioni restano confrontabili nel tempo
      mx = stretta ? 16 : 40; su = 72; giu = 24;
    } else {
      // La rete arriva già con lo spazio per i nomi, in una disposizione per ogni larghezza di schermo.
      const q = W < 600 ? 2 : W < 1000 ? 1 : 0;
      if (q !== quadro) { quadro = q; nominati.forEach(n => { [n.x, n.y] = n.posti[q]; }); }
      x0 = y0 = 0; [x1, y1] = dati.riquadri[q]; mx = 6; su = 66; giu = 8;
    }
    bx = (W - 2 * mx) / Math.max(1e-6, x1 - x0);
    by = (H - su - giu) / Math.max(1e-6, y1 - y0);
    if (!dati.assi) { const m = Math.min(bx, by) * 1.6; bx = Math.min(bx, m); by = Math.min(by, m); }
    s = Math.min(bx, by);
    return {k: 1, tx: (W - (x0 + x1) * bx) / 2, ty: su + (H - su - giu - (y1 - y0) * by) / 2 - y0 * by};
  }

  // --- nomi: ognuno cerca il primo posto libero attorno al suo nodo --------------
  const tocca = (a, b, agio = 0) => a[0] < b[2] - agio && a[2] > b[0] + agio && a[1] < b[3] - agio && a[3] > b[1] + agio;
  const coperto = (a, b) => Math.max(0, Math.min(a[2], b[2]) - Math.max(a[0], b[0])) * Math.max(0, Math.min(a[3], b[3]) - Math.max(a[1], b[1]));
  const POSTI = [];
  for (const d of [0, 1, 2, 3, 4, 5]) for (const a of [...(dati.assi ? [0, 180, 270, 90] : [90, 270, 0, 180]), 315, 45, 225, 135, 337, 22, 202, 157]) POSTI.push([a * Math.PI / 180, d]);
  const caratteri = n => {
    const px = (forma(n) === 'cerchio' ? (W < 1000 ? 12 : W < 1300 ? 14 : 15) : (W < 1000 ? 11 : W < 1300 ? 12.5 : 13.5)) * Math.min(1.35, Math.pow(v.k, .22));
    return [`${forma(n) === 'cerchio' ? 600 : 500} ${px.toFixed(1)}px ${FONT}`, px];
  };
  function disponiNomi() {
    etichette = [];
    const occupati = [], cerchi = nominati.filter(n => forma(n) === 'cerchio').map(n => {
      const [x, y] = centro(n), r = raggio(n) + 1;
      return [n, [x - r, y - r, x + r, y + r]];
    });
    // Nella vista d'insieme i nomi lasciano libere anche le scritte degli assi.
    if (dati.assi && v.k <= 1.05) for (const [, x, y, w] of scritte(casa.tx, casa.ty)) occupati.push([x - casa.tx, y - 15 - casa.ty, x + w - casa.tx, y + 15 - casa.ty]);
    const metti = (n, testo, obbligo, solo) => {
      const [font, px] = caratteri(n), pill = forma(n) === 'pillola';
      ctx.font = font;
      const w = ctx.measureText(testo).width + (pill ? 18 : 6), h = px + (pill ? 11 : 5), r = raggio(n);
      const [x, y] = centro(n);
      const prova = q => {
        if (pill && q < 0) return [x - w / 2, y - h / 2, x + w / 2, y + h / 2];
        const [a, d] = POSTI[q], ca = Math.cos(a), sa = Math.sin(a), dist = r + 4 + d * 15;
        const cx = x + ca * (dist + w / 2 * Math.abs(ca)), cy = y + sa * (dist + h / 2);
        return [cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2];
      };
      // Nella vista d'insieme nessun nome esce dal riquadro.
      const dentro = b => v.k > 1.05 || (b[0] + casa.tx > 6 && b[2] + casa.tx < W - 6 && b[1] + casa.ty > 62 && b[3] + casa.ty < H - 6);
      const libero = b => dentro(b) && !occupati.some(o => tocca(b, o)) && !cerchi.some(([m, o]) => m !== n && tocca(b, o, solo ? 6 : 0))
        && !(pill && cerchi.some(([, o]) => tocca(b, o, solo ? 6 : 0)));
      const ordine = solo || [...(pill ? [-1] : []), n.posto, ...POSTI.keys()].slice(0, obbligo ? undefined : 30);
      let q = ordine.find(q => (q >= 0 || pill) && libero(prova(q)));
      if (q === undefined && !obbligo) return false;
      if (q === undefined) {
        // Nessun posto libero: quello che copre meno. Un nome non sparisce mai.
        const costo = b => [...occupati, ...cerchi.map(c => c[1])].reduce((t, o) => t + coperto(b, o), dentro(b) ? 0 : 1e6);
        q = ordine.map(q => [costo(prova(q)), q]).sort((a, b) => a[0] - b[0])[0][1];
      }
      n.posto = q;
      const b = prova(q);
      occupati.push([b[0] - 3, b[1] - 2, b[2] + 3, b[3] + 2]);
      etichette.push({n, testo, b, font, pill, filo: q >= 12, x, y});
      return true;
    };
    // La disposizione riserva a ogni tema il posto sul suo nodo: chi non ci sta viene messo per ultimo.
    for (const n of PILLOLE) n.conNome = metti(n, n.nome, false, [-1]);
    for (const n of nominati) if (forma(n) === 'cerchio' || !n.conNome) n.conNome = metti(n, n.nome, true);
    // Da vicino compaiono anche i titoli delle notizie, dove c'è spazio e solo se sono nel riquadro.
    if (v.k > 3 && punti.length) for (const n of punti) {
      const [x, y] = schermo(n);
      if (x > 0 && x < W && y > 0 && y < H) metti(n, n.nome.length > 44 ? n.nome.slice(0, 43) + '…' : n.nome, false);
    }
    kPosti = v.k; txPosti = v.tx; tyPosti = v.ty;
  }

  // --- disegno --------------------------------------------------------------------
  const acceso = n => { const f = scelto || sopra; return !f || n === f || f.vicini.has(n.i); };
  function rettangolo(x, y, w, h, r) { ctx.beginPath(); ctx.roundRect(x, y, w, h, r); }
  function disegna() {
    const dpr = Math.min(3, devicePixelRatio || 1);
    if (tela.width !== Math.round(W * dpr) || tela.height !== Math.round(H * dpr)) { tela.width = Math.round(W * dpr); tela.height = Math.round(H * dpr); }
    // Sul telefono, finché la mappa è intera, un dito che scorre in verticale muove la pagina.
    tela.style.touchAction = stretta && v.k <= 1.05 ? 'pan-y' : 'none';
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, W, H);
    // Trascinando, i nomi seguono i nodi: si ridispongono solo a mappa ferma, per i titoli appena entrati nel riquadro.
    const ferma = !meta && !inerzia && !dita.size;
    if (Math.abs(v.k - kPosti) > 1e-4 || (v.k > 3 && ferma && (v.tx !== txPosti || v.ty !== tyPosti))) disponiNomi();
    const fuoco = scelto || sopra, spento = 1 - .86 * sfuma;
    if (dati.assi) assi();

    for (const [a, b] of dati.archi) {
      const na = nodi[a], nb = nodi[b], lieve = forma(na) === 'punto' || forma(nb) === 'punto';
      const vivo = fuoco && (na === fuoco || nb === fuoco);
      // Una notizia sta accanto a un nodo; gli altri suoi legami si vedono quando serve.
      const secondario = lieve && na.padre !== b && nb.padre !== a;
      if ((dati.assi || secondario) && !vivo) continue;
      const [x1, y1] = schermo(na), [x2, y2] = schermo(nb);
      ctx.globalAlpha = fuoco && !vivo ? spento : 1;
      ctx.strokeStyle = vivo ? '#1f4fd8' : lieve ? '#e3e8ef' : '#b3c0d0';
      ctx.lineWidth = vivo ? (lieve ? .8 : 2) : lieve ? .8 : 1.3;
      ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
    }
    for (const n of punti) {
      const [x, y] = schermo(n), r = raggio(n);
      if (x < -r || x > W + r || y < -r || y > H + r) continue;
      ctx.globalAlpha = (acceso(n) ? 1 : spento) * (dati.assi && !(fuoco && acceso(n)) ? .45 : 1);
      ctx.fillStyle = colore(n);
      ctx.beginPath(); ctx.arc(x, y, r, 0, 7); ctx.fill();
    }
    for (const e of etichette) if (e.filo) {
      ctx.globalAlpha = acceso(e.n) ? 1 : spento;
      const cx = Math.max(e.b[0], Math.min(e.b[2], e.x)), cy = Math.max(e.b[1], Math.min(e.b[3], e.y));
      ctx.strokeStyle = MUTED; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(e.x + v.tx, e.y + v.ty); ctx.lineTo(cx + v.tx, cy + v.ty); ctx.stroke();
    }
    for (const n of nominati) if (n.margine) {
      const [x, y] = schermo(n), estremi = (c, m, scala, t) => [Math.max(-1, c - m), Math.min(1, c + m)].map(e => e * scala * v.k + t);
      const [xa, xb] = estremi(n.x, n.margine[0], bx, v.tx), [ya, yb] = estremi(n.y, n.margine[1], by, v.ty);
      ctx.globalAlpha = acceso(n) ? (n === fuoco ? 1 : .5) : spento;
      ctx.strokeStyle = colore(n); ctx.lineWidth = n === fuoco ? 2.5 : 1.5;
      ctx.beginPath(); ctx.moveTo(xa, y); ctx.lineTo(xb, y); ctx.moveTo(x, ya); ctx.lineTo(x, yb); ctx.stroke();
    }
    for (const n of nominati) {
      const pill = forma(n) === 'pillola';
      if (pill && n.conNome && n.posto === -1) continue;
      const [x, y] = schermo(n), r = pill ? 4 : raggio(n);
      ctx.globalAlpha = acceso(n) ? 1 : spento;
      ctx.fillStyle = colore(n); ctx.strokeStyle = '#fff'; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.arc(x, y, r, 0, 7); ctx.fill(); ctx.stroke();
      if (n === fuoco) { ctx.strokeStyle = INK; ctx.beginPath(); ctx.arc(x, y, r + 3, 0, 7); ctx.stroke(); }
    }
    ctx.textBaseline = 'middle'; ctx.textAlign = 'center';
    for (const e of etichette) {
      const x = e.b[0] + v.tx, y = e.b[1] + v.ty, w = e.b[2] - e.b[0], h = e.b[3] - e.b[1];
      if (x > W || x + w < 0 || y > H || y + h < 0) continue;
      ctx.globalAlpha = acceso(e.n) ? 1 : spento;
      ctx.font = e.font;
      if (e.pill) {
        rettangolo(x, y, w, h, h / 2);
        ctx.fillStyle = e.n === fuoco ? colore(e.n) : '#fff'; ctx.fill();
        ctx.strokeStyle = colore(e.n); ctx.lineWidth = 1.2; ctx.stroke();
        ctx.fillStyle = e.n === fuoco ? '#fff' : INK;
      } else {
        ctx.strokeStyle = '#fff'; ctx.lineWidth = 4; ctx.lineJoin = 'round';
        ctx.strokeText(e.testo, x + w / 2, y + h / 2 + 1);
        ctx.fillStyle = forma(e.n) === 'punto' ? MUTED : INK;
      }
      ctx.fillText(e.testo, x + w / 2, y + h / 2 + 1);
    }
    ctx.globalAlpha = 1;
  }
  function assi() {
    const ox = v.tx, oy = v.ty;
    ctx.fillStyle = '#f3f6fb';
    ctx.fillRect(Math.max(0, ox), 0, W, Math.max(0, Math.min(H, oy)));
    ctx.fillRect(0, Math.max(0, oy), Math.max(0, Math.min(W, ox)), H);
    ctx.strokeStyle = INK; ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(ox, 0); ctx.lineTo(ox, H); ctx.moveTo(0, oy); ctx.lineTo(W, oy); ctx.stroke();
    ctx.textBaseline = 'middle'; ctx.textAlign = 'center';
    for (const [t, x, y, w] of scritte(ox, oy)) {
      rettangolo(x, y - 15, w, 30, 15); ctx.fillStyle = INK; ctx.fill();
      ctx.fillStyle = '#fff'; ctx.fillText(t, x + w / 2, y + 1);
    }
  }
  // I nomi degli assi restano sempre sul bordo del riquadro: [testo, x, y, larghezza].
  function scritte(ox, oy) {
    ctx.font = `600 ${stretta ? 13 : 16}px ${FONT}`;
    const largo = t => ctx.measureText(t).width + 20, {sx, dx, su, giu} = dati.assi;
    const y = Math.max(84, Math.min(H - 60, oy)), accanto = t => Math.max(8, Math.min(W - largo(t) - 8, ox - largo(t) - 8));
    return [[sx, 8, y, largo(sx)], [dx, W - 8 - largo(dx), y, largo(dx)], [su, accanto(su), 80, largo(su)], [giu, accanto(giu), H - 24, largo(giu)]];
  }

  // --- animazione -------------------------------------------------------------------
  function passo() {
    sporco = false;
    let ancora = false;
    if (meta) {
      const q = FERMO ? 1 : .2;
      v.k += (meta.k - v.k) * q; v.tx += (meta.tx - v.tx) * q; v.ty += (meta.ty - v.ty) * q;
      if (Math.abs(meta.k - v.k) < 1e-3 * meta.k && Math.abs(meta.tx - v.tx) + Math.abs(meta.ty - v.ty) < .4) { Object.assign(v, meta); meta = null; } else ancora = true;
    } else if (inerzia) {
      v.tx += inerzia[0]; v.ty += inerzia[1]; inerzia[0] *= .92; inerzia[1] *= .92;
      if (Math.hypot(...inerzia) < .2) inerzia = null; else ancora = true;
    }
    const f = scelto || sopra ? 1 : 0;
    if (sfuma !== f) { sfuma += (f - sfuma) * (FERMO ? 1 : .25); if (Math.abs(f - sfuma) < .02) sfuma = f; else ancora = true; }
    disegna();
    if (ancora) aggiorna();
  }
  const aggiorna = () => { if (!sporco) { sporco = true; requestAnimationFrame(passo); } };
  function zoom(f, x = W / 2, y = H / 2) {
    const da = meta || v, k = Math.max(.6, Math.min(14, da.k * f)), q = k / da.k;
    meta = {k, tx: x - (x - da.tx) * q, ty: y - (y - da.ty) * q}; inerzia = null; aggiorna();
  }
  function vola(n) {
    const k = Math.max(v.k, stretta ? 2.6 : 1.7), [x, y] = centro(n).map(c => c / v.k);
    const cx = stretta ? W / 2 : (W - 360) / 2, cy = stretta ? H * .26 : H / 2;
    meta = {k, tx: cx - x * k, ty: cy - y * k}; inerzia = null; aggiorna();
  }

  // --- scheda di dettaglio ------------------------------------------------------------
  let scheda = null;
  function scegli(n, sposta) {
    if (scheda) scheda.remove();
    scheda = null; scelto = n; nota.hidden = true; vai.value = n && forma(n) !== 'punto' ? n.i : '';
    if (!n) return aggiorna();
    scheda = crea('div', 'scheda'); scheda.setAttribute('role', 'region'); scheda.setAttribute('aria-label', n.nome);
    const x = crea('button', 'chiudi', '×'); x.type = 'button'; x.setAttribute('aria-label', 'Chiudi'); x.onclick = () => scegli(null);
    const h = crea('h4'); h.append(collegamento(n));
    scheda.append(x, h);
    if (n.sotto) scheda.append(crea('p', '', n.sotto));
    if (n.testo) scheda.append(crea('p', '', n.testo));
    const vicini = [...n.vicini].map(i => nodi[i]);
    for (const [id, g] of Object.entries(dati.gruppi)) {
      const lista = vicini.filter(m => m.gruppo === id);
      if (!lista.length) continue;
      scheda.append(crea('h5', '', `${g.nome} (${lista.length})`));
      if (g.forma === 'punto') {
        const ul = crea('ul');
        for (const m of lista.slice(0, 60)) { const li = crea('li'); li.append(collegamento(m)); if (m.sotto) li.append(crea('small', '', m.sotto)); ul.append(li); }
        if (lista.length > 60) ul.append(crea('li', '', `… e altre ${lista.length - 60}`));
        scheda.append(ul);
      } else {
        const d = crea('div', 'voci');
        for (const m of lista) { const b = crea('button', '', m.nome); b.type = 'button'; b.onclick = () => scegli(m, true); d.append(b); }
        scheda.append(d);
      }
    }
    scheda.onkeydown = e => { if (e.key === 'Escape') { scegli(null); tela.focus({preventScroll: true}); } };
    guscio.append(scheda);
    if (sposta) vola(n);
    else {
      // La scheda non deve coprire ciò che è stato appena scelto.
      const [x, y] = schermo(n);
      if (stretta ? y > H * .4 : x > W - 420) meta = {...v, tx: v.tx + (stretta ? 0 : W - 480 - x), ty: v.ty + (stretta ? H * .24 - y : 0)};
      aggiorna();
    }
    aggiorna();
  }
  function collegamento(n) {
    if (!/^https?:\/\//i.test(n.url || '')) return crea('span', '', n.nome);
    const a = crea('a', '', n.nome); a.href = n.url; a.target = '_blank'; a.rel = 'noopener';
    return a;
  }

  // --- comandi --------------------------------------------------------------------------
  const barra = crea('div', 'comandi'), vai = crea('select');
  vai.setAttribute('aria-label', 'Vai a un elemento della mappa');
  vai.append(new Option('Vai a…', ''));
  for (const [id, g] of Object.entries(dati.gruppi)) {
    const lista = nominati.filter(n => n.gruppo === id).sort((a, b) => a.nome.localeCompare(b.nome, 'it'));
    if (!lista.length) continue;
    const og = crea('optgroup'); og.label = g.nome;
    lista.forEach(n => og.append(new Option(n.nome, n.i)));
    vai.append(og);
  }
  vai.onchange = () => scegli(vai.value === '' ? null : nodi[+vai.value], true);
  const tasto = (nome, disegno, fa) => {
    const b = crea('button'); b.type = 'button'; b.title = nome; b.setAttribute('aria-label', nome);
    b.innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${disegno}"/></svg>`;
    b.onclick = fa; return b;
  };
  const intero = () => {
    if (document.fullscreenElement) return document.exitFullscreen();
    if (guscio.requestFullscreen) return guscio.requestFullscreen().catch(() => guscio.classList.toggle('intera'));
    guscio.classList.toggle('intera');
  };
  barra.append(vai, crea('span', 'spazio'), tasto('Ingrandisci', 'M12 5v14M5 12h14', () => zoom(1.6)),
    tasto('Rimpicciolisci', 'M5 12h14', () => zoom(1 / 1.6)),
    tasto('Mostra tutto', 'M4 12a8 8 0 1 0 2.5-5.8M4 4v5h5', () => { scegli(null); meta = {...casa}; aggiorna(); }),
    tasto('Schermo intero', 'M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5', intero));
  guscio.append(barra);

  // --- puntatore, rotella, tastiera -------------------------------------------------------
  const dove = e => { const r = tela.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
  function colpito(x, y, agio) {
    for (const e of etichette) if (x >= e.b[0] + v.tx && x <= e.b[2] + v.tx && y >= e.b[1] + v.ty && y <= e.b[3] + v.ty) return e.n;
    let meglio = null, minima = Infinity;
    for (const n of nodi) {
      const [nx, ny] = schermo(n), d = Math.hypot(nx - x, ny - y) - raggio(n);
      if (d < agio && d < minima) { minima = d; meglio = n; }
    }
    return meglio;
  }
  const dita = new Map();
  let presa = null, mossa = 0, pinza = 0, rotella = false;
  tela.addEventListener('pointerdown', e => {
    tela.setPointerCapture(e.pointerId);
    const p = dove(e); dita.set(e.pointerId, p); meta = inerzia = null; nota.hidden = true;
    if (dita.size === 1) {
      mossa = 0;
      const n = colpito(...p, e.pointerType === 'touch' ? 16 : 4);
      presa = {n, sposta: dati.spostabili && e.pointerType === 'mouse' && n && n.padre == null && forma(n) !== 'punto', vx: 0, vy: 0};
      tela.classList.add('presa');
    } else { const [a, b] = [...dita.values()]; pinza = Math.hypot(a[0] - b[0], a[1] - b[1]); mossa = 99; }
  });
  tela.addEventListener('pointermove', e => {
    const p = dove(e), prima = dita.get(e.pointerId);
    if (!prima) {
      if (e.movementX || e.movementY) rotella = true;
      if (e.pointerType !== 'mouse') return;
      const n = colpito(...p, 4);
      tela.classList.toggle('mano', !!n);
      if (n !== sopra) { sopra = n; aggiorna(); }
      nota.hidden = !n || n === scelto;
      if (n && n !== scelto) {
        nota.textContent = n.nome;
        if (n.sotto) nota.append(crea('small', '', n.sotto));
        nota.style.left = Math.min(p[0] + 14, W - Math.min(300, nota.offsetWidth) - 8) + 'px';
        nota.style.top = (p[1] + nota.offsetHeight + 24 > H ? p[1] - nota.offsetHeight - 10 : p[1] + 18) + 'px';
      }
      return;
    }
    const dx = p[0] - prima[0], dy = p[1] - prima[1];
    dita.set(e.pointerId, p); mossa += Math.abs(dx) + Math.abs(dy);
    if (dita.size === 2) {
      const [a, b] = [...dita.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]), cx = (a[0] + b[0]) / 2, cy = (a[1] + b[1]) / 2;
      const k = Math.max(.6, Math.min(14, v.k * d / (pinza || d))), q = k / v.k;
      v.tx = cx - (cx - v.tx) * q + dx / 2; v.ty = cy - (cy - v.ty) * q + dy / 2; v.k = k; pinza = d;
    } else if (presa && mossa > 4) {
      if (presa.sposta) {
        presa.n.x += dx / (bx * v.k); presa.n.y += dy / (by * v.k); kPosti = 0;
      } else { v.tx += dx; v.ty += dy; presa.vx = dx * .6 + presa.vx * .4; presa.vy = dy * .6 + presa.vy * .4; presa.t = e.timeStamp; }
    }
    aggiorna();
  });
  const lascia = e => {
    if (!dita.delete(e.pointerId)) return;
    if (dita.size) return;
    tela.classList.remove('presa');
    if (e.type === 'pointerup' && mossa <= 4) scegli(presa.n === scelto ? null : presa.n);
    else if (!presa.sposta && !FERMO && e.timeStamp - presa.t < 60) inerzia = [presa.vx, presa.vy];
    aggiorna();
  };
  tela.addEventListener('pointerup', lascia);
  tela.addEventListener('pointercancel', lascia);
  tela.addEventListener('pointerleave', () => { rotella = false; if (sopra) { sopra = null; aggiorna(); } nota.hidden = true; });
  // La rotella ingrandisce solo se il puntatore si è mosso sulla mappa: chi sta scorrendo la pagina non resta bloccato.
  tela.addEventListener('wheel', e => {
    if (!rotella && !e.ctrlKey) return;
    e.preventDefault();
    zoom(Math.exp(-e.deltaY * (e.deltaMode ? 30 : 1) * (e.ctrlKey ? .01 : .0016)), ...dove(e));
  }, {passive: false});
  tela.addEventListener('dblclick', e => zoom(2, ...dove(e)));
  tela.addEventListener('keydown', e => {
    const m = {ArrowLeft: [60, 0], ArrowRight: [-60, 0], ArrowUp: [0, 60], ArrowDown: [0, -60]}[e.key];
    if (m) { const da = meta || v; meta = {k: da.k, tx: da.tx + m[0], ty: da.ty + m[1]}; aggiorna(); }
    else if (e.key === '+' || e.key === '=') zoom(1.4);
    else if (e.key === '-') zoom(1 / 1.4);
    else if (e.key === 'Escape') { scegli(null); guscio.classList.remove('intera'); }
    else return;
    e.preventDefault();
  });

  // Il riquadro può nascere nascosto: si adatta quando prende dimensione o cambia larghezza.
  const osserva = new ResizeObserver(() => {
    const w = guscio.clientWidth, h = guscio.clientHeight;
    if (!w || !h || (w === W && h === H)) return;
    W = w; H = h; stretta = W < 640; daCapo();
    casa = adatta(); Object.assign(v, casa); meta = inerzia = null; aggiorna();
  });
  osserva.observe(guscio);
  // I nomi si misurano con il carattere vero: quando arriva, si ricalcolano.
  const daCapo = () => { kPosti = 0; nodi.forEach(n => { n.posto = forma(n) === 'pillola' ? -1 : 0; }); };
  const carattere = () => { daCapo(); if (W) aggiorna(); };
  document.fonts.addEventListener('loadingdone', carattere);
  Promise.all([500, 600].map(p => document.fonts.load(`${p} 15px ${FONT}`))).then(carattere);
  radice._firma = dati.firma;
  radice._stacca = () => { osserva.disconnect(); document.fonts.removeEventListener('loadingdone', carattere); radice._firma = null; };
  return radice._stacca;
}
