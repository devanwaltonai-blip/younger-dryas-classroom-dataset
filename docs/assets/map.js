/* Watch the world change: ice sheets, dated sites and big animals on one map with a time slider. */
(() => {
  'use strict';
  const { $, $$, load, time, fmt, esc, BINS } = window.YD;
  const host = $('#map-stage'); if (!host) return;
  const VIEWS = {
    world: { name: 'World', box: [-170, -56, 180, 84] },
    europe: { name: 'Europe and the Near East', box: [-14, 26, 62, 72] },
    namerica: { name: 'North America', box: [-170, 12, -48, 84] },
    easia: { name: 'East Asia', box: [98, 20, 150, 56] }
  };
  const LAYERS = { ice: 'Ice sheets', sites: 'Dated human sites', fauna: 'Big animals', famous: 'Famous sites' };
  const on = { ice: true, sites: true, fauna: true, famous: false };
  host.innerHTML = `
    <div class="chips" role="group" aria-label="Where to look">${Object.entries(VIEWS).map(([k, v], i) => `<button type="button" data-view="${k}" aria-pressed="${!i}">${v.name}</button>`).join('')}</div>
    <div class="canvas-wrap"><canvas aria-label="Map of ice sheets, dated archaeological sites and dated large-mammal bones for the chosen century" role="img"></canvas><div class="tip" hidden></div></div>
    <div id="map-time"></div>
    <div class="chips" role="group" aria-label="Layers">${Object.entries(LAYERS).map(([k, v]) => `<button type="button" data-layer="${k}" aria-pressed="${on[k]}">${v}</button>`).join('')}</div>
    <div class="legend"><span><i style="color:#DFF1FB"></i>ice sheet</span><span><i style="color:#FF7A2F"></i>site with a date in this century</span><span><i style="color:#7C6A58"></i>site dated at some other time</span><span><i style="color:#35C7E8"></i>bone of an animal now extinct</span><span><i style="color:#C6D36A"></i>bone of an animal that survived</span><span><i style="color:#FFC83D"></i>famous site in use (point at a ring to read about it)</span></div>
    <div class="readouts">
      <div class="readout"><b id="m-sites">–</b><span>sites with a date this century, in view</span></div>
      <div class="readout"><b id="m-fauna">–</b><span>dated bones of now-extinct animals within 250 years, in view</span></div>
      <div class="readout"><b id="m-ice">–</b><span>million km² of ice in North America and Eurasia</span></div>
    </div>
    <p class="says" id="map-says"></p>`;
  const cv = $('canvas', host), g = cv.getContext('2d'), tip = $('.tip', host), wrap = $('.canvas-wrap', host);
  let view = 'world', W = 0, H = 0, sx = 1, sy = 1, ox = 0, oy = 0, base = null, D = null, age = 13450, bin = 25;

  const X = lon => ox + (lon - VIEWS[view].box[0]) * sx, Y = lat => oy + (VIEWS[view].box[3] - lat) * sy;
  const inView = (lon, lat) => { const b = VIEWS[view].box; return lon >= b[0] && lon <= b[2] && lat >= b[1] && lat <= b[3]; };
  function rings(ctx, list) { for (const r of list) { ctx.moveTo(X(r[0][0]), Y(r[0][1])); for (let i = 1; i < r.length; i++) ctx.lineTo(X(r[i][0]), Y(r[i][1])); ctx.closePath(); } }

  function size() {
    const b = VIEWS[view].box, dpr = Math.min(2, devicePixelRatio || 1), cw = wrap.clientWidth;
    if (!cw) { base = null; return; } // not laid out yet: the ResizeObserver calls again
    const k = Math.cos((b[1] + b[3]) / 2 * Math.PI / 180), k2 = view === 'world' ? 1 : k; // stretch east-west less away from the equator
    const aspect = ((b[3] - b[1])) / ((b[2] - b[0]) * k2);
    W = Math.round(cw * dpr); H = Math.round(Math.min(cw * aspect, (innerHeight || 900) * .78) * dpr);
    cv.width = W; cv.height = H; cv.style.height = H / dpr + 'px';
    sx = W / (b[2] - b[0]); sy = H / (b[3] - b[1]); ox = 0; oy = 0;
    base = document.createElement('canvas'); base.width = W; base.height = H;
    const c = base.getContext('2d');
    c.fillStyle = '#0A1A27'; c.fillRect(0, 0, W, H);
    c.beginPath(); rings(c, D.land.polygons); rings(c, D.land.holes || []); c.fillStyle = '#2B3F4E'; c.fill('evenodd');
    c.beginPath(); rings(c, D.land.lakes || []); c.fillStyle = '#0A1A27'; c.fill();
    c.strokeStyle = 'rgba(255,255,255,.07)'; c.lineWidth = dpr; // graticule
    for (let lon = -180; lon <= 180; lon += 30) { c.beginPath(); c.moveTo(X(lon), 0); c.lineTo(X(lon), H); c.stroke(); }
    for (let lat = -60; lat <= 90; lat += 30) { c.beginPath(); c.moveTo(0, Y(lat)); c.lineTo(W, Y(lat)); c.stroke(); }
  }
  const slice = (src, a) => { // the most recent mapped outline at or before this moment
    const s = D.ice.slices.filter(s => s.source === src && s.age_calBP >= a - 1).sort((p, q) => p.age_calBP - q.age_calBP)[0];
    return s && s.age_calBP - a < (src === 'DATED-1' ? 1000 : 500) + 1 ? s : null;
  };

  function draw() {
    if (!base) return;
    const dpr = W / wrap.clientWidth, r = (view === 'world' ? 2.1 : 3.4) * dpr;
    g.drawImage(base, 0, 0);
    let iceArea = 0;
    if (on.ice) for (const src of ['NADI-1', 'DATED-1']) {
      const s = slice(src, age); if (!s) continue; iceArea += s.area_km2 || 0;
      g.beginPath(); rings(g, s.polygons); rings(g, s.holes || []);
      g.fillStyle = 'rgba(223,241,251,.9)'; g.fill('evenodd'); g.strokeStyle = '#8CCBF2'; g.lineWidth = 1.5 * dpr; g.stroke();
    }
    let nS = 0, nF = 0;
    if (on.sites) {
      g.fillStyle = 'rgba(124,106,88,.55)';
      for (const s of D.sites) if (inView(s[0], s[1]) && !s[3].includes(bin)) g.fillRect(X(s[0]) - r * .45, Y(s[1]) - r * .45, r * .9, r * .9);
      for (const s of D.sites) if (inView(s[0], s[1]) && s[3].includes(bin)) {
        nS++; const x = X(s[0]), y = Y(s[1]);
        g.fillStyle = 'rgba(255,122,47,.28)'; g.beginPath(); g.arc(x, y, r * 2.6, 0, 7); g.fill();
        g.fillStyle = '#FF7A2F'; g.beginPath(); g.arc(x, y, r, 0, 7); g.fill();
      }
    }
    if (on.fauna) for (const f of D.fauna) if (inView(f[0], f[1]) && Math.abs(f[2] - age) <= 250) {
      if (f[3]) nF++; const x = X(f[0]), y = Y(f[1]), q = r * 1.5;
      g.fillStyle = f[3] ? '#35C7E8' : '#C6D36A'; g.beginPath(); g.moveTo(x, y - q); g.lineTo(x + q, y); g.lineTo(x, y + q); g.lineTo(x - q, y); g.closePath(); g.fill();
      g.strokeStyle = '#0A1A27'; g.lineWidth = dpr; g.stroke();
    }
    if (on.famous) {
      g.font = `700 ${Math.round(15 * dpr)}px "Atkinson Hyperlegible Next", sans-serif`; g.textBaseline = 'middle';
      for (const k of D.keys) if (inView(k.lon, k.lat)) {
        const live = k.start >= age && k.end <= age, x = X(k.lon), y = Y(k.lat);
        g.strokeStyle = live ? '#FFC83D' : 'rgba(255,255,255,.45)'; g.lineWidth = 2.5 * dpr; g.beginPath(); g.arc(x, y, r * 2.2, 0, 7); g.stroke();
        
      }
    }
    const num = window.YD.num, off = 'layer switched off';
    num($('#m-sites'), on.sites ? fmt(nS) : null, off);
    num($('#m-fauna'), on.fauna ? fmt(nF) : null, off);
    num($('#m-ice'), on.ice ? fmt(iceArea / 1e6, 1) : null, off);
    const p = window.YD.periodOf(age);
    $('#map-says').textContent = { late_glacial: 'The ice age is ending. North America and Scandinavia are still under ice kilometres thick.', bolling_allerod: 'Sudden warmth. The ice pulls back and people move north behind it.', younger_dryas: 'The cold is back. Watch northern Europe: do the lights thin out?', early_holocene: 'Warm again, for good. The last of the big ice melts away and sites multiply.' }[p.id];
  }

  function hover(e) {
    if (!on.famous || !D) return tip.hidden = true;
    const b = cv.getBoundingClientRect(), k = W / b.width, px = (e.clientX - b.left) * k, py = (e.clientY - b.top) * k;
    let best = null, bd = (22 * k) ** 2;
    for (const s of D.keys) if (inView(s.lon, s.lat)) { const d = (X(s.lon) - px) ** 2 + (Y(s.lat) - py) ** 2; if (d < bd) { bd = d; best = s; } }
    if (!best) return tip.hidden = true;
    tip.hidden = false;
    tip.innerHTML = `<b>${esc(best.name)}</b>, ${esc(best.country)}<br>${esc(best.culture)} · ${fmt(best.start)} to ${fmt(best.end)} years ago<br>${esc(best.why)}`;
    const tx = Math.min(b.width - 330, Math.max(6, e.clientX - b.left + 16)), ty = e.clientY - b.top + 18;
    tip.style.left = tx + 'px'; tip.style.top = (ty + 150 > b.height ? Math.max(6, ty - 190) : ty) + 'px';
  }

  Promise.all(['land', 'ice', 'sites', 'fauna', 'keysites'].map(load)).then(([land, ice, sites, fauna, keys]) => {
    D = { land, ice, sites: sites.sites, fauna: fauna.dates, keys };
    size();
    time($('#map-time'), { value: 13450, speed: 330, onInput: (a, i) => { age = a; bin = i; draw(); } });
    host.addEventListener('click', e => {
      const v = e.target.closest('[data-view]'), l = e.target.closest('[data-layer]');
      if (v) { view = v.dataset.view; $$('[data-view]', host).forEach(b => b.setAttribute('aria-pressed', b === v)); size(); draw(); }
      if (l) { const k = l.dataset.layer; on[k] = !on[k]; l.setAttribute('aria-pressed', on[k]); draw(); if (!on.famous) tip.hidden = true; }
    });
    cv.addEventListener('pointermove', hover); cv.addEventListener('pointerleave', () => tip.hidden = true);
    let t, lastW = wrap.clientWidth; new ResizeObserver(() => { if (wrap.clientWidth === lastW && base) return; lastW = wrap.clientWidth; clearTimeout(t); t = setTimeout(() => { size(); draw(); }, base ? 150 : 0); }).observe(wrap);
  }).catch(err => { host.innerHTML = '<p class="says">The map data did not load. Try reloading the page.</p>'; console.error(err); });
})();
