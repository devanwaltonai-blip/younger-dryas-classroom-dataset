/* Three things to look at: a landscape drowning, a wall on the sea floor, and stone points to sort. */
(() => {
  'use strict';
  const { $, $$, load, time, fmt, esc } = window.YD;

  /* ---------- drown a landscape ---------- */
  const dHost = $('#drown-stage');
  if (dHost) Promise.all([load('elevation_index'), load('sea'), load('sites')]).then(([idx, sea, sites]) => {
    const NAMES = { D01: 'Doggerland', D03: 'Sundaland', D06: 'Persian Gulf', D02: 'Beringia' };
    const BLURB = {
      D01: 'Between Britain and Denmark: a plain of rivers, marsh and low hills, hunted across for thousands of years.',
      D03: 'South-east Asia: today’s islands of Sumatra, Java and Borneo were the high ground of one landmass.',
      D06: 'The floor of today’s Gulf was a river valley fed by the Tigris and Euphrates.',
      D02: 'The land bridge between Asia and America. People had already crossed before it went under.'
    };
    const grids = ['D01', 'D03', 'D06', 'D02'].map(id => idx.grids.find(g => g.id === id)).filter(Boolean);
    dHost.innerHTML = `
      <div class="chips" role="group" aria-label="Landscape">${grids.map((g, i) => `<button type="button" data-g="${g.id}" aria-pressed="${!i}">${NAMES[g.id]}</button>`).join('')}</div>
      <p class="says" id="d-blurb" style="min-height:0"></p>
      <div class="canvas-wrap" style="max-width:860px;justify-self:center"><canvas role="img" aria-label="Map of land and sea for the chosen sea level"></canvas></div>
      <div id="d-time"></div>
      <div class="legend"><span><i style="color:#F2B04C"></i>dry land then, sea floor today</span><span><i style="color:#5F7F63"></i>land today</span><span><i style="color:#1565A8"></i>sea then</span><span><i style="color:#FF5A1F"></i>site with a date in this century</span></div>
      <div class="readouts">
        <div class="readout"><b id="d-level">–</b><span>metres: sea level compared with today</span></div>
        <div class="readout"><b id="d-extra">–</b><span>km² of dry land that is sea floor today</span></div>
        <div class="readout"><b id="d-gb">–</b><span>times the area of Great Britain</span></div>
        <div class="readout"><b id="d-rate">–</b><span>km² lost to the sea in this century</span></div>
      </div>`;
    const cv = $('canvas', dHost), g2 = cv.getContext('2d');
    let cur = null, elev = null, img = null, level = -70, bin = 25;
    const areaAt = lv => { let a = 0; const { width: w, height: h, row_km2 } = cur; for (let y = 0, i = 0; y < h; y++) { let n = 0; for (let x = 0; x < w; x++, i++) { const e = elev[i]; if (e > lv && e <= 0) n++; } a += n * row_km2[y]; } return a; };
    const paint = () => {
      if (!elev) return;
      const { width: w, height: h } = cur, px = img.data;
      for (let i = 0, j = 0; i < w * h; i++, j += 4) {
        const e = elev[i]; let r, g, b;
        if (e === -9999) { r = 20; g = 40; b = 60; }
        else if (e > 0) { const k = Math.min(1, e / 500); r = 95 + 80 * k; g = 127 + 55 * k; b = 99 + 60 * k; }
        else if (e > level) { const k = Math.min(1, (e - level) / 60); r = 222 + 26 * k; g = 150 + 48 * k; b = 54 + 40 * k; }
        else { const k = Math.min(1, (level - e) / 150); r = 33 - 20 * k; g = 120 - 62 * k; b = 190 - 70 * k; }
        px[j] = r; px[j + 1] = g; px[j + 2] = b; px[j + 3] = 255;
      }
      g2.putImageData(img, 0, 0);
      g2.fillStyle = '#FF5A1F'; g2.strokeStyle = '#0A1A27'; g2.lineWidth = 1.5;
      if (!cur.crosses_antimeridian) for (const s of sites.sites) if (s[0] > cur.west && s[0] < cur.east && s[1] > cur.south && s[1] < cur.north && s[3].includes(bin)) {
        g2.beginPath(); g2.arc((s[0] - cur.west) / cur.dlon, (cur.north - s[1]) / cur.dlat, 5, 0, 7); g2.fill(); g2.stroke();
      }
      const a = areaAt(level), prev = bin > 0 ? sea.curve.sea_level_m[bin - 1] : null;
      $('#d-level').textContent = fmt(level);
      $('#d-extra').textContent = fmt(Math.round(a / 1000) * 1000);
      $('#d-gb').textContent = fmt(a / 209000, 1);
      window.YD.num($('#d-rate'), prev == null ? null : fmt(Math.max(0, Math.round((areaAt(prev) - a) / 100) * 100)), 'first century: nothing earlier to compare');
    };
    const pick = id => {
      cur = grids.find(g => g.id === id); elev = null;
      $('#d-blurb').textContent = BLURB[id];
      const im = new Image();
      im.onload = () => {
        cv.width = cur.width; cv.height = cur.height;
        const c = document.createElement('canvas'); c.width = cur.width; c.height = cur.height;
        const x = c.getContext('2d', { willReadFrequently: true }); x.imageSmoothingEnabled = false; x.drawImage(im, 0, 0);
        const d = x.getImageData(0, 0, cur.width, cur.height).data; elev = new Int16Array(cur.width * cur.height);
        for (let i = 0, j = 0; i < elev.length; i++, j += 4) elev[i] = d[j + 2] > 0 ? -9999 : d[j] * 256 + d[j + 1] - 1000;
        img = g2.createImageData(cur.width, cur.height); paint();
      };
      im.src = cur.file;
    };
    dHost.addEventListener('click', e => { const b = e.target.closest('[data-g]'); if (!b) return; $$('[data-g]', dHost).forEach(x => x.setAttribute('aria-pressed', x === b)); pick(b.dataset.g); });
    pick(grids[0].id);
    time($('#d-time'), { value: 15950, speed: 200, onInput: (a, i) => { bin = i; level = sea.curve.sea_level_m[i] ?? level; paint(); } });
  }).catch(console.error);

  /* ---------- spot the wall ---------- */
  const sHost = $('#spot-stage');
  if (sHost) load('blinkerwall').then(b => {
    const d = b.detail, w0 = d.source_window_px, k = d.width / (w0.col1 - w0.col0);
    const trace = b.wall.trace_source_px.map(([x, y]) => [(x - w0.col0) * k, (y - w0.row0) * k]);
    sHost.innerHTML = `<div class="canvas-wrap" style="cursor:crosshair"><img src="${d.file}" width="${d.width}" height="${d.height}" alt="Shaded relief of the sea floor: a rough ridge runs from lower left to upper right, with smooth sea bed scored by straight survey lines on either side.">
      <svg viewBox="0 0 ${d.width} ${d.height}" style="position:absolute;inset:0;height:100%" aria-hidden="true"></svg></div>
      <p class="says" id="spot-says">The picture is 1.6 km wide. The straight parallel scratches are the tracks of the survey ship, not the wall. Click or tap where you think the wall is.</p>
      <div class="row"><button type="button" class="tag small" id="spot-again" hidden>Hide it and try again</button><a class="tag small ice" href="https://doi.org/10.1073/pnas.2312008121">Check against the published paper</a></div>`;
    const svg = $('svg', sHost), wrap = $('.canvas-wrap', sHost);
    const dist = (px, py) => { let m = 1e9; for (let i = 1; i < trace.length; i++) { const [ax, ay] = trace[i - 1], [bx, by] = trace[i], t = Math.max(0, Math.min(1, ((px - ax) * (bx - ax) + (py - ay) * (by - ay)) / ((bx - ax) ** 2 + (by - ay) ** 2))); m = Math.min(m, Math.hypot(px - ax - t * (bx - ax), py - ay - t * (by - ay))); } return m * d.pixel_size_m; };
    wrap.addEventListener('click', e => {
      const r = wrap.getBoundingClientRect(), px = (e.clientX - r.left) / r.width * d.width, py = (e.clientY - r.top) / r.height * d.height, m = dist(px, py);
      svg.innerHTML = `<polyline points="${trace.map(p => p.join(',')).join(' ')}" fill="none" stroke="#FFC83D" stroke-width="7" stroke-dasharray="2 16" stroke-linecap="round"/><circle cx="${px}" cy="${py}" r="16" fill="none" stroke="#FF5A1F" stroke-width="7"/>`;
      $('#spot-says').innerHTML = `${m < 25 ? 'You found it.' : m < 90 ? 'Close.' : 'Not quite.'} Your click was about <b>${fmt(Math.round(m / 5) * 5)} metres</b> from the dotted line: a thin, slightly wavy thread just south of the rough ridge. It is about ${fmt(b.wall.published_length_m)} m long and less than a metre high. <b>Be careful:</b> the dotted line was traced by eye for this page by an AI, from this same image. It is not the researchers’ own map. How would you check it?`;
      $('#spot-again').hidden = false;
    });
    $('#spot-again').addEventListener('click', () => { svg.innerHTML = ''; $('#spot-again').hidden = true; $('#spot-says').textContent = 'Click or tap where you think the wall is.'; });
  }).catch(console.error);

  /* ---------- older or younger? ---------- */
  const pHost = $('#points-stage');
  if (pHost) load('points').then(p => {
    const deck = p.points.map((x, i) => [x, (i * 17 + 11) % 60]).sort((a, b) => a[1] - b[1]).map(x => x[0]);
    let i = 0, right = 0, n = 0;
    pHost.innerHTML = `<div class="two"><div style="background:#fff;border-radius:12px;display:grid;place-items:center;min-height:300px;padding:24px"><img id="pt-img" alt="Outline of a stone point" style="height:240px;width:auto;image-rendering:auto"></div>
      <div class="stack"><p class="says" id="pt-says"></p>
      <div class="row"><button type="button" class="tag small cold" data-a="late_palaeolithic">Before the cold ended</button><button type="button" class="tag small warm" data-a="mesolithic">After it</button></div>
      <button type="button" class="tag small ice" id="pt-next" hidden>Next point</button><div class="score" id="pt-score" aria-live="polite"></div></div></div>
      <p class="note">Every outline has been stretched to the same height, so you cannot use size. In real life that is the biggest clue: the later points are tiny. Labels come from the excavation each point belongs to, not from judging each point.</p>`;
    const show = () => { const x = deck[i % deck.length]; $('#pt-img', pHost).src = x.file; $('#pt-says').textContent = `Point ${i % deck.length + 1} of ${deck.length}. Made before the Younger Dryas ended, or after?`; $$('[data-a]', pHost).forEach(b => b.disabled = false); $('#pt-next').hidden = true; };
    pHost.addEventListener('click', e => {
      const b = e.target.closest('[data-a]'); if (b && !b.disabled) {
        const x = deck[i % deck.length], ok = b.dataset.a === x.period; n++; right += ok;
        $$('[data-a]', pHost).forEach(q => q.disabled = true);
        $('#pt-says').innerHTML = `<b>${ok ? 'Yes.' : 'No.'}</b> ${x.period === 'mesolithic' ? 'After: an Early Mesolithic microlith' : 'Before: a backed point of the Federmesser groups'} from ${esc(x.site)}, ${esc(x.country)}${x.dating_BP ? ` (layer dated ${esc(x.dating_BP)} BP)` : ''}.`;
        $('#pt-score').innerHTML = `<span><b>${right}</b> right out of <b>${n}</b></span><span>Guessing would get about <b>${Math.round(n / 2)}</b></span>`;
        $('#pt-next').hidden = false; $('#pt-next').focus();
      }
      if (e.target.closest('#pt-next')) { i++; show(); }
    });
    show();
  }).catch(console.error);
})();
