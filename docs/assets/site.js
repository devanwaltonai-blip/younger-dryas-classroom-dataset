/* Shared helpers for every interactive on the page, then the simpler interactives themselves.
   Other scripts (map.js, land.js, cases.js) use window.YD. */
(() => {
  'use strict';
  const REPO = 'https://github.com/devanwaltonai-blip/younger-dryas-classroom-dataset';
  const RAW = REPO.replace('github.com', 'raw.githubusercontent.com') + '/main/';
  const BINS = Array.from({ length: 80 }, (_, i) => 15950 - i * 100);
  const PERIODS = [
    { id: 'late_glacial', name: 'Late glacial', from: 16000, to: 14650, say: 'the cold end of the ice age' },
    { id: 'bolling_allerod', name: 'Bølling-Allerød warm period', from: 14650, to: 12850, say: 'sudden warmth' },
    { id: 'younger_dryas', name: 'Younger Dryas', from: 12850, to: 11650, say: 'the cold comes back' },
    { id: 'early_holocene', name: 'Early Holocene', from: 11650, to: 8000, say: 'the warm world we know' }
  ];
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const fmt = (n, d = 0) => n == null || isNaN(n) ? '–' : Number(n).toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
  const periodOf = a => PERIODS.find(p => a <= p.from && a > p.to) || PERIODS[3];
  const el = (tag, attrs = {}, html = '') => { const e = document.createElement(tag); for (const k in attrs) e.setAttribute(k, attrs[k]); e.innerHTML = html; return e; };
  const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const cache = {};
  const load = name => cache[name] ||= fetch(`data/${name}.json`).then(r => { if (!r.ok) throw new Error(name); return r.json(); });
  const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* cold-to-warm colour for a Greenland temperature (deg C) */
  const lerp = (a, b, t) => a + (b - a) * t;
  const STOPS = [[-50, [8, 60, 120]], [-45, [11, 111, 194]], [-40, [140, 203, 242]], [-36, [255, 236, 190]], [-32, [255, 170, 80]], [-29, [226, 88, 28]]];
  function tempColor(t) {
    if (t == null) return 'rgb(60,80,96)';
    for (let i = 1; i < STOPS.length; i++) if (t <= STOPS[i][0] || i === STOPS.length - 1) {
      const [t0, c0] = STOPS[i - 1], [t1, c1] = STOPS[i], k = Math.max(0, Math.min(1, (t - t0) / (t1 - t0)));
      return `rgb(${c0.map((c, j) => Math.round(lerp(c, c1[j], k))).join(',')})`;
    }
  }
  let greenland = null; // 80 century means, filled when core.json arrives
  function paintCore(canvas) {
    const w = canvas.width = canvas.clientWidth * 2 || 1600, h = canvas.height = canvas.clientHeight * 2 || 120, g = canvas.getContext('2d');
    const temps = greenland || BINS.map(() => null), bw = w / temps.length;
    temps.forEach((t, i) => { g.fillStyle = tempColor(t); g.fillRect(Math.floor(i * bw), 0, Math.ceil(bw) + 1, h); });
    g.fillStyle = 'rgba(255,255,255,.22)'; // faint annual-layer lines
    for (let x = 0; x < w; x += 7) g.fillRect(x, 0, 1, h);
  }

  /* time control: el becomes an ice-core slider. opts: {value (cal BP), onInput(age, index), play:true} */
  function time(host, opts = {}) {
    host.classList.add('time');
    host.innerHTML = `<div class="bar"><span class="when" aria-live="polite"></span><span class="period-name"></span>${opts.play === false ? '' : '<button type="button" class="tag small sun" data-play>Play</button>'}</div>
      <div class="track"><canvas aria-hidden="true"></canvas><input type="range" min="0" max="79" step="1" aria-label="${esc(opts.label || 'Time, from 16,000 to 8,000 years ago')}"></div>
      <div class="ticks" aria-hidden="true"><span>16,000 yr ago</span><span>14,000</span><span>12,000</span><span>10,000</span><span>8,000</span></div>`;
    const input = $('input', host), when = $('.when', host), pn = $('.period-name', host), btn = $('[data-play]', host);
    let timer = null;
    const show = () => {
      const i = +input.value, age = BINS[i], p = periodOf(age);
      when.textContent = `${fmt(age)} years ago`; pn.textContent = p.name;
      pn.className = 'period-name ' + (p.id === 'younger_dryas' || p.id === 'late_glacial' ? 'cold' : 'warm');
      input.setAttribute('aria-valuetext', `${fmt(age)} years ago, ${p.name}`);
      opts.onInput && opts.onInput(age, i);
    };
    const stop = () => { clearInterval(timer); timer = null; if (btn) btn.textContent = 'Play'; };
    input.addEventListener('input', () => { stop(); show(); });
    btn && btn.addEventListener('click', () => {
      if (timer) return stop();
      if (+input.value >= 79) input.value = 0;
      btn.textContent = 'Pause';
      timer = setInterval(() => { if (+input.value >= 79) return stop(); input.value = +input.value + 1; show(); }, opts.speed || 260);
    });
    const api = { set(age) { input.value = Math.max(0, Math.min(79, Math.round((15950 - age) / 100))); show(); }, get: () => BINS[+input.value], repaint: () => paintCore($('canvas', host)), stop };
    paintCore($('canvas', host)); api.set(opts.value || 13450);
    timers.push(api);
    return api;
  }
  const timers = [];

  /* small SVG line chart with the four periods shaded. series: [{pts:[[age,value],...], color, width, dash, name}] */
  function chart(host, o) {
    const W = o.width || 1000, H = o.height || 440, m = { l: 96, r: 44, t: 26, b: 62 }, x0 = o.from || 16000, x1 = o.to || 8000;
    const all = o.series.flatMap(s => s.pts.filter(p => p[1] != null && p[0] <= x0 && p[0] >= x1).map(p => p[1]));
    let lo = o.min ?? Math.min(...all), hi = o.max ?? Math.max(...all); if (lo === hi) hi = lo + 1;
    const pad = (hi - lo) * .08; if (o.min == null) lo -= pad; if (o.max == null) hi += pad;
    const X = a => m.l + (x0 - a) / (x0 - x1) * (W - m.l - m.r), Y = v => H - m.b - (v - lo) / (hi - lo) * (H - m.t - m.b);
    const dark = o.dark, ink = dark ? '#fff' : '#0E2334', soft = dark ? 'rgba(255,255,255,.28)' : 'rgba(14,35,52,.2)';
    let s = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(o.label || '')}" style="font:600 21px var(--body)">`;
    for (const p of PERIODS) if (!o.noBand && p.from > x1 && p.to < x0) {
      const a = X(Math.min(p.from, x0)), b = X(Math.max(p.to, x1));
      s += `<rect x="${a}" y="${m.t}" width="${b - a}" height="${H - m.t - m.b}" fill="${p.id === 'younger_dryas' ? (dark ? 'rgba(140,203,242,.2)' : 'rgba(11,111,194,.13)') : 'none'}"/>`;
      if (p.id === 'younger_dryas') s += `<text x="${(a + b) / 2}" y="${m.t + 26}" text-anchor="middle" fill="${dark ? '#8CCBF2' : '#0B6FC2'}" style="font:800 21px var(--display)">Younger Dryas</text>`;
    }
    const ticks = o.ticks || 4;
    for (let i = 0; i <= ticks; i++) { const v = lo + (hi - lo) * i / ticks, y = Y(v); s += `<line x1="${m.l}" x2="${W - m.r}" y1="${y}" y2="${y}" stroke="${soft}"/><text x="${m.l - 12}" y="${y + 7}" text-anchor="end" fill="${ink}">${fmt(v, o.decimals ?? (hi - lo < 8 ? 1 : 0))}</text>`; }
    for (let a = Math.ceil(x1 / 2000) * 2000; a <= x0; a += 2000) s += `<text x="${X(a)}" y="${H - m.b + 30}" text-anchor="middle" fill="${ink}">${fmt(a)}</text>`;
    s += `<text x="${(m.l + W - m.r) / 2}" y="${H - 6}" text-anchor="middle" fill="${ink}">years ago</text>`;
    if (o.unit) s += `<text x="${m.l + 8}" y="${m.t - 6}" fill="${ink}">${esc(o.unit)}</text>`;
    for (const sr of o.series) {
      let d = '', pen = false;
      for (const [a, v] of sr.pts) { if (v == null || a > x0 || a < x1) { pen = false; continue; } d += `${pen ? 'L' : 'M'}${X(a).toFixed(1)} ${Y(v).toFixed(1)}`; pen = true; }
      s += `<path d="${d}" fill="none" stroke="${sr.color}" stroke-width="${sr.width || 5}" stroke-linejoin="round" stroke-linecap="round" ${sr.dash ? `stroke-dasharray="${sr.dash}"` : ''}/>`;
    }
    if (o.mark != null) s += `<line x1="${X(o.mark)}" x2="${X(o.mark)}" y1="${m.t}" y2="${H - m.b}" stroke="${dark ? '#FFC83D' : '#0E2334'}" stroke-width="4"/>`;
    host.innerHTML = s + '</svg>';
    return { X, Y, W, H, m, lo, hi, svg: host.firstChild, unX: px => x0 - (px - m.l) / (W - m.l - m.r) * (x0 - x1), unY: py => lo + (H - m.b - py) / (H - m.t - m.b) * (hi - lo) };
  }
  const nearest = (pts, age) => pts.reduce((b, p) => Math.abs(p[0] - age) < Math.abs(b[0] - age) ? p : b, pts[0]);
  const meanIn = (arr, from, to) => { const v = arr.filter((x, i) => x != null && BINS[i] <= from && BINS[i] > to); return v.length ? v.reduce((a, b) => a + b, 0) / v.length : null; };

  /* A readout number. With no value it says why in small type instead of going blank. */
  const num = (node, text, why) => {
    if (!node) return;
    const none = text == null || text === '–';
    node.classList.toggle('none', none); node.textContent = none ? (why || 'no reading here') : text;
  };
  /* Shrink any readout number that is wider than its column (long numbers, narrow screens). */
  const fitOne = b => {
    if (b.classList.contains('none')) { b.style.fontSize = ''; return; }
    b.style.fontSize = b.dataset.fit || '';
    const col = b.parentElement.clientWidth, r = document.createRange(); r.selectNodeContents(b);
    const w = r.getBoundingClientRect().width;
    if (col && w > col) { b.dataset.fit = (parseFloat(getComputedStyle(b).fontSize) * col / w * 0.97).toFixed(1) + 'px'; b.style.fontSize = b.dataset.fit; }
  };
  let fitQueued = false;
  const fitAll = reset => { if (reset) $$('.readout b').forEach(b => { b.dataset.fit = ''; }); $$('.readout b').forEach(fitOne); };
  new MutationObserver(() => { if (!fitQueued) { fitQueued = true; requestAnimationFrame(() => { fitQueued = false; fitAll(); }); } })
    .observe(document.body, { subtree: true, childList: true, characterData: true });
  addEventListener('resize', () => fitAll(true));
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => fitAll(true));

  window.YD = { REPO, RAW, BINS, PERIODS, $, $$, el, esc, fmt, num, periodOf, load, time, chart, tempColor, nearest, meanIn, reduced };

  /* ---------- page furniture ---------- */
  const io = new IntersectionObserver(es => es.forEach(e => e.isIntersecting && (e.target.classList.add('in'), io.unobserve(e.target))), { threshold: .12 });
  $$('.rise').forEach(e => io.observe(e));
  $$('a[data-repo]').forEach(a => a.href = REPO + (a.dataset.repo || ''));
  $$('.coreband').forEach(b => b.appendChild(el('canvas', { 'aria-hidden': 'true' })));
  const repaint = () => { $$('.coreband canvas').forEach(paintCore); timers.forEach(t => t.repaint()); };
  addEventListener('resize', repaint);

  load('core').then(core => {
    greenland = core.regions[0].t.greenland_temp_C; repaint();
    people(core);
  }).catch(console.error);
  load('climate').then(c => { readIce(c); drawIt(c); }).catch(console.error);
  load('audit').then(audit).catch(console.error);
  load('tables').then(tables).catch(console.error);

  /* ---------- 1. read the ice: scrub through the core ---------- */
  function readIce(c) {
    const host = $('#ice'); if (!host) return;
    const f = c.fine, T = f.gisp2_temperature, sea = load('sea'), core = load('core');
    Promise.all([sea, core]).then(([sea, core]) => {
      const sites = BINS.map((_, i) => core.regions.reduce((n, r) => n + (r.t.n_sites[i] || 0), 0));
      const draw = age => {
        chart($('#ice-chart'), { series: [{ pts: T, color: '#8CCBF2', width: 5 }], dark: true, mark: age, unit: '°C', label: 'Greenland temperature from 16,000 to 8,000 years ago' });
        const i = Math.round((15950 - age) / 100), t = nearest(T, age)[1], ch4 = nearest(f.methane, age), dust = nearest(f.greenland_dust, age);
        $('#r-temp').textContent = fmt(t, 1) + '°';
        $('#r-temp').style.color = tempColor(t);
        // these two records stop before the end of the window: say so instead of showing nothing
        const stops = pts => `this record stops ${fmt(Math.round(Math.min(...pts.map(p => p[0])) / 100) * 100)} years ago`;
        num($('#r-ch4'), Math.abs(ch4[0] - age) < 150 ? fmt(ch4[1]) : null, stops(f.methane));
        num($('#r-dust'), Math.abs(dust[0] - age) < 150 ? fmt(dust[1]) : null, stops(f.greenland_dust));
        $('#r-sea').textContent = fmt(sea.curve.sea_level_m[i]);
        $('#r-sites').textContent = fmt(sites[i]);
      };
      time($('#ice-time'), { value: 13450, onInput: draw });
    });
  }

  /* ---------- 2. you draw it ---------- */
  function drawIt(c) {
    const host = $('#guess'); if (!host) return;
    const T = c.fine.gisp2_temperature, known = T.filter(p => p[0] >= 13000), truth = T.filter(p => p[0] <= 13000 && p[0] >= 10000);
    const start = known[known.length - 1], guess = new Map();
    const say = $('#guess-says'), btn = $('#guess-show'), again = $('#guess-again');
    let ch, done = false;
    const render = () => {
      const g = [...guess].sort((a, b) => b[0] - a[0]);
      const series = [{ pts: known, color: '#0E2334', width: 6 }, { pts: [start, ...g], color: '#E2581C', width: 6, dash: '2 12' }];
      if (done) series.push({ pts: truth, color: '#0B6FC2', width: 6 });
      ch = chart(host, { series, noBand: !done, from: 16000, to: 10000, min: -52, max: -28, unit: '°C', label: 'Greenland temperature. Draw your guess for the years after 13,000 years ago.' });
      if (!done) ch.svg.insertAdjacentHTML('beforeend', `<text x="${ch.X(11500)}" y="${ch.Y(-30)}" text-anchor="middle" fill="#B4410C" style="font:800 26px var(--display)">${guess.size ? '' : 'Draw here →'}</text>`);
      ch.svg.style.cursor = done ? 'default' : 'crosshair'; ch.svg.style.touchAction = 'none';
    };
    let last = null;
    const put = e => {
      const r = ch.svg.getBoundingClientRect(), px = (e.clientX - r.left) / r.width * ch.W, py = (e.clientY - r.top) / r.height * ch.H;
      const age = Math.max(10000, Math.round(ch.unX(px) / 100) * 100), t = Math.max(-52, Math.min(-28, ch.unY(py)));
      if (age >= 13000) { last = null; return; }
      // a fast drag skips centuries: fill the gap in a straight line from the last point
      const from = last || [age, t], step = age < from[0] ? -100 : 100;
      for (let a = from[0]; a !== age; a += step) guess.set(a, from[1] + (t - from[1]) * (a - from[0]) / (age - from[0]));
      guess.set(age, t); last = [age, t];
      const ready = Math.min(...guess.keys()) <= 11500;
      render(); btn.disabled = !ready;
      say.textContent = ready ? 'Ready when you are. You can keep adjusting the line.' : 'Keep going: draw further to the right.';
    };
    let down = false;
    host.addEventListener('pointerdown', e => { if (done) return; down = true; last = null; host.setPointerCapture(e.pointerId); put(e); });
    host.addEventListener('pointermove', e => down && !done && put(e));
    host.addEventListener('pointerup', () => down = false);
    host.addEventListener('pointercancel', () => down = false);
    // keyboard users cannot draw: let them choose a shape instead
    const quick = $('#guess-quick');
    if (quick) quick.addEventListener('click', e => {
      const k = e.target.closest('[data-shape]'); if (!k || done) return;
      guess.clear();
      for (let a = 12900; a >= 10000; a -= 100) guess.set(a, start[1] + { up: 4, flat: 0, down: -6 }[k.dataset.shape] * Math.min(1, (13000 - a) / 1500));
      render(); btn.disabled = false; say.textContent = 'Ready when you are.';
    });
    btn.addEventListener('click', () => {
      done = true; render(); btn.hidden = true; again.hidden = false; if (quick) quick.hidden = true;
      const yd = [...guess].filter(([a]) => a <= 12800 && a >= 11700).map(p => p[1]);
      const mine = yd.length ? yd.reduce((a, b) => a + b, 0) / yd.length : null, real = c.records.find(r => r.id === 'gisp2_temperature');
      const diff = mine == null ? null : mine - real.yd;
      say.innerHTML = `The blue line is what the ice recorded. Greenland averaged <b>${fmt(real.ba, 1)} °C</b> in the warm period, then <b>${fmt(real.yd, 1)} °C</b> for the next 1,200 years, then jumped to <b>${fmt(real.eh, 1)} °C</b>. ` +
        (diff == null ? '' : Math.abs(diff) < 2.5 ? 'You were close. Had you heard of the Younger Dryas before?' : diff > 0 ? `Your guess for those cold centuries was about ${fmt(diff, 0)} degrees too warm. Almost everyone expects the warming to carry on.` : `Your guess was about ${fmt(-diff, 0)} degrees too cold: you expected a bigger crash than the one that came.`);
    });
    again.addEventListener('click', () => { guess.clear(); done = false; if (quick) quick.hidden = false; btn.hidden = false; btn.disabled = true; again.hidden = true; say.textContent = 'The dark line stops 13,000 years ago, in a warm spell. Drag across the chart to draw what you think came next.'; render(); });
    render();
  }

  /* ---------- 3. did people leave? ---------- */
  function people(core) {
    const host = $('#people-chart'); if (!host) return;
    const pick = ['EUR_N', 'EUR_S', 'LEV_S', 'LEV_N', 'ANAT', 'JAPAN', 'NAM_W', 'NAM_E', 'SAM'].map(id => core.regions.find(r => r.id === id)).filter(Boolean);
    const chips = $('#people-regions'), nullBtn = $('#people-null'), says = $('#people-says');
    let cur = pick[0], showNull = false;
    chips.innerHTML = pick.map(r => `<button type="button" aria-pressed="${r === cur}" data-id="${r.id}">${esc(r.name)}</button>`).join('');
    const draw = () => {
      const d = cur.t.density_index.map((v, i) => [BINS[i], v]), n = cur.t.constant_population_index.map((v, i) => [BINS[i], v]);
      const series = [{ pts: d, color: '#E2581C', width: 6 }]; if (showNull) series.unshift({ pts: n, color: '#0E2334', width: 4, dash: '10 9' });
      chart(host, { series, min: 0, unit: 'index', decimals: 1, label: `Dated human activity in ${cur.name}` });
      const ba = meanIn(cur.t.density_index, 13850, 12850), yd = meanIn(cur.t.density_index, 12850, 11650), nb = meanIn(cur.t.constant_population_index, 13850, 12850), ny = meanIn(cur.t.constant_population_index, 12850, 11650);
      const row = core.summary.find(s => s.region === cur.id && s.period === 'younger_dryas') || {};
      const ch = (yd / ba - 1) * 100, chn = (ny / nb - 1) * 100;
      $('#p-change').textContent = (ch > 0 ? '+' : '') + fmt(ch) + '%';
      num($('#p-carry'), row.carry_on_pct == null ? null : fmt(row.carry_on_pct) + '%', 'too few sites to say');
      $('#p-sites').textContent = fmt(cur.n_sites);
      says.innerHTML = `<b>${esc(cur.name)}.</b> Dated activity in the Younger Dryas was ${Math.abs(ch) < 8 ? 'about the same as' : ch < 0 ? `<span class="cold">${fmt(-ch)}% lower than</span>` : `<span class="warm">${fmt(ch)}% higher than</span>`} in the thousand years before it.` +
        (showNull ? ` A steady population would have shown a change of ${chn > 0 ? '+' : ''}${fmt(chn)}% from the dating method alone, so ${Math.abs(ch) > 3 * Math.max(4, Math.abs(chn)) ? 'this change is far bigger than the method can explain.' : 'be careful: much of this could be the method, not the people.'}` : ' Before you believe it, turn on the dashed line.') +
        (cur.n_sites < 150 ? ` Only ${fmt(cur.n_sites)} dated sites here: small numbers jump around.` : '');
    };
    chips.addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; cur = pick.find(r => r.id === b.dataset.id); $$('button', chips).forEach(x => x.setAttribute('aria-pressed', x === b)); draw(); });
    nullBtn.addEventListener('click', () => { showNull = !showNull; nullBtn.setAttribute('aria-pressed', showNull); draw(); });
    draw();
  }

  /* ---------- 4. check the machine ---------- */
  function audit(data) {
    const host = $('#audit'); if (!host) return;
    const names = { culture_groups: 'Culture names', material_groups: 'What was dated', point_type_groups: 'Spear point styles' };
    const nice = k => k.replace(/_/g, ' ');
    let task = 'culture_groups', i = 0; const score = { n: 0, you: 0, openai: 0, gemini: 0 };
    const tabs = $('#audit-tasks'); tabs.innerHTML = Object.keys(names).map(k => `<button type="button" aria-pressed="${k === task}" data-k="${k}">${names[k]}</button>`).join('');
    const show = () => {
      const t = data[task], it = t.items[i % t.items.length];
      host.innerHTML = `<p class="small">${esc(t.prompt.replace('"{}"', '').replace(/[:\s]+$/, ''))}:</p><p class="label">“${esc(it.text)}”</p>
        <div class="opts">${Object.keys(t.categories).map(k => `<button type="button" data-k="${k}" title="${esc(t.categories[k])}">${esc(nice(k))}</button>`).join('')}</div>
        <div class="says" id="audit-says">Which group would you put it in? Hover over a group to read its definition.</div>`;
      $('.opts', host).addEventListener('click', e => {
        const b = e.target.closest('button'); if (!b || b.disabled) return;
        $$('.opts button', host).forEach(x => { x.disabled = true; if (x.dataset.k === it.final) x.classList.add('final'); });
        b.classList.add('you');
        score.n++; score.you += b.dataset.k === it.final; score.openai += it.openai === it.final; score.gemini += it.gemini === it.final;
        $('#audit-says').innerHTML = `<span class="who"><span>Model A (OpenAI): <b>${esc(nice(it.openai))}</b>, ${fmt(it.oc * 100)}% sure</span><span>Model B (Google): <b>${esc(nice(it.gemini))}</b>, ${fmt(it.gc * 100)}% sure</span></span>
          <span>Label used in the dataset (orange outline): <b>${esc(nice(it.final))}</b>, decided by ${it.by === 'third review' ? 'a third AI because the two disagreed' : 'the two models agreeing'}.${it.note ? ' Reviewer’s note: ' + esc(it.note) : ''} ${b.dataset.k === it.final ? 'You agree.' : 'You disagree. Who is right? Nobody has checked with a specialist.'}</span>`;
        $('#audit-score').innerHTML = `<span><b>${score.n}</b> checked</span><span>You matched the dataset <b>${score.you}</b></span><span>Model A <b>${score.openai}</b></span><span>Model B <b>${score.gemini}</b></span>`;
        $('#audit-next').hidden = false; $('#audit-next').focus();
      });
      $('#audit-next').hidden = true;
    };
    tabs.addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; task = b.dataset.k; i = 0; $$('button', tabs).forEach(x => x.setAttribute('aria-pressed', x === b)); show(); });
    $('#audit-next').addEventListener('click', () => { i++; show(); });
    show();
  }

  /* ---------- 5. the tables ---------- */
  function tables(list) {
    const host = $('#tables'); if (!host) return;
    const q = $('#table-q'), count = $('#table-count');
    const draw = () => {
      const s = q.value.trim().toLowerCase();
      const hit = list.filter(t => !s || (t.id + ' ' + t.title + ' ' + t.what + ' ' + t.columns.map(c => c[0] + ' ' + c[1]).join(' ')).toLowerCase().includes(s));
      count.textContent = `${hit.length} of ${list.length} tables`;
      host.innerHTML = hit.map(t => `<details><summary><b>${esc(t.title)}</b><span class="meta">${fmt(t.rows)} rows × ${t.cols}</span><span class="what">${esc(t.what)}</span></summary>
        <div class="inner"><p class="trap" style="max-width:none">${esc(t.first)}</p>
        <div class="row"><a class="tag small" href="${RAW}classroom/${t.file}" download>Download CSV (${fmt(t.kb)} kB)</a><a class="tag small ice" href="${REPO}/blob/main/classroom/${t.file}">Preview on GitHub</a></div>
        <p class="small"><b>File:</b> <code>classroom/${esc(t.file)}</code> &nbsp; <b>Licences of sources:</b> ${esc(t.licences)}${t.ai === 'yes' ? ' &nbsp; <b>Has AI-coded columns.</b>' : ''}</p>
        <div class="scroll"><table><thead><tr><th>Column</th><th>Meaning</th><th>Unit</th><th>Example</th></tr></thead><tbody>${t.columns.map(c => `<tr><td>${esc(c[0])}</td><td>${esc(c[1])}</td><td>${esc(c[2])}</td><td>${esc(c[3])}</td></tr>`).join('')}</tbody></table></div></div></details>`).join('');
    };
    q.addEventListener('input', draw); draw();
  }

  /* copy buttons */
  document.addEventListener('click', e => {
    const b = e.target.closest('[data-copy]'); if (!b) return;
    navigator.clipboard.writeText($(b.dataset.copy).textContent.trim()).then(() => { const t = b.textContent; b.textContent = 'Copied'; setTimeout(() => b.textContent = t, 1400); });
  });
})();
