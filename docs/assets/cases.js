/* The case file (three suspects), three site dossiers, the challenge questions and the investigations. */
(() => {
  'use strict';
  const { $, $$, load, chart, fmt, esc } = window.YD;
  const bars = (rows, max, unit = '%') => `<div class="verdict">${rows.map(r => `<div class="barrow"><span>${esc(r[0])}</span><i style="width:${Math.max(1, r[1] / max * 100)}%;background:${r[2] || 'var(--sun)'}"></i><span>${fmt(r[1])}${unit}</span></div>`).join('')}</div>`;

  load('cases').then(c => {
    suspects(c); dossiers(c); challenge(c.challenge);
  }).catch(console.error);
  investigations();

  /* ---------- who did it? ---------- */
  function suspects(c) {
    const host = $('#suspect-cards'); if (!host) return;
    const L = c.laacher, Hi = c.hiawatha, gap = L.last_ring[1] - L.last_ring[2] - 12850, na = c.fire['North America'];
    const z = a => (na.find(r => r[0] === a) || [])[1];
    host.innerHTML = `
      <article class="suspect"><div class="two">
        <div class="stack"><p class="no">Suspect 1</p><h3>A flood of fresh water</h3>
          <p>Meltwater from the North American ice sheet pours into the ocean, slows the current that carries heat north, and Europe and Greenland freeze. Most researchers think something like this happened. The argument is over which way the water went.</p>
          <p><b>What the tables show.</b> Both exits got fresher just as the cold began. Off the St Lawrence, to the east, the reading falls from ${fmt(c.melt[0].before, 2)} to ${fmt(c.melt[0].after, 2)}. In the Beaufort Sea, to the north, it falls from ${fmt(c.melt[1].before, 2)} to ${fmt(c.melt[1].after, 2)}.</p>
          <p class="trap">The northern core has an even bigger dip 1,800 years earlier, with no Younger Dryas after it. And its ages were worked out from depth by us, not measured.</p>
          <p class="small"><code>causes/meltwater_series.csv</code> · <code>climate/climate_100yr.csv</code> (bermuda_overturning)</p></div>
        <div class="stack"><div class="chart" id="c-melt"></div><div class="legend"><span><i style="color:#E2581C"></i>east: off the St Lawrence</span><span><i style="color:#0B6FC2"></i>north: Beaufort Sea</span></div><p class="small">Oxygen isotopes in sea-floor shells. Lower means fresher water at the surface.</p></div>
      </div></article>
      <article class="suspect"><div class="two">
        <div class="stack"><p class="no">Suspect 2</p><h3>A volcano</h3>
          <p>The Laacher See eruption in Germany was a very large one: it buried whole forests in ash. Big eruptions cool the planet for a few years. Could this one have tipped the climate over?</p>
          <p><b>What the tables show.</b> ${L.n} radiocarbon measurements on three trees buried by the ash. One measurement alone can only be pinned down to within about ${fmt(L.single_date_width)} years. Matching the whole sequence of rings puts the last ring of one tree at ${fmt(L.last_ring[0])} to ${fmt(L.last_ring[1])} years before 1950, ${L.last_ring[2]} year before the eruption. That is about <b>${fmt(Math.round(gap / 5) * 5)} years before</b> the cold began.</p>
          <p class="trap">“Too early” assumes the two dates are on exactly the same timescale. One comes from tree rings and one from ice layers. Being 150 years out is small, and people still argue about it.</p>
          <p class="small"><code>causes/laacher_see_tree_rings.csv</code></p></div>
        <div class="stack"><div class="chart" id="c-laacher"></div><p class="small">Each dot is one measurement on a tree ring. The wiggle is what lets a floating tree be locked to the calendar.</p></div>
      </div></article>
      <article class="suspect"><div class="two">
        <div class="stack"><p class="no">Suspect 3</p><h3>Something from space</h3>
          <p>A comet or asteroid breaks up over North America, sets the continent on fire, and the smoke and meltwater bring back the cold. A 31 km crater found under the Greenland ice in 2018 looked like a possible scar.</p>
          <p><b>What the tables show.</b> ${Hi.n} age measurements on grains from the crater. Not one is younger than ${fmt(Hi.youngest_Ma)} million years. The ${Hi.n_used} best crystals average <b>${fmt(Hi.age_Ma, 1)} million years</b>. And the continent-wide fire? Charcoal in North American lakes ticks up when the cold begins (${fmt(z(13250), 2)} to ${z(12750) > 0 ? '+' : ''}${fmt(z(12750), 2)}), then falls back (${fmt(z(12250), 2)}): a bump, not a firestorm.</p>
          <p class="trap">Ruling out one crater does not rule out every impact. But a claim needs its own evidence, and most researchers find the rest of the evidence unconvincing.</p>
          <p class="small"><code>causes/hiawatha_crater_dates.csv</code> · <code>causes/fire_charcoal_500yr.csv</code></p></div>
        <div class="stack"><div class="chart" id="c-hiawatha"></div><p class="small">Every measured age from the crater, on a scale where each step is ten times older. The orange line is where the Younger Dryas would be.</p></div>
      </div></article>`;
    chart($('#c-melt'), { width: 620, height: 420, from: 14500, to: 11000, decimals: 1, unit: '‰', label: 'Oxygen isotopes at two meltwater exits, 14,500 to 11,000 years ago',
      series: [{ pts: c.melt[1].pts, color: '#0B6FC2', width: 4 }, { pts: c.melt[0].pts, color: '#E2581C', width: 4 }] });
    // tree rings: radiocarbon age against years before the eruption
    (() => {
      const W = 620, H = 420, m = { l: 96, r: 20, t: 20, b: 62 }, xs = L.pts.map(p => p[0]), ys = L.pts.map(p => p[1]);
      const x0 = Math.max(...xs), y0 = Math.min(...ys) - 20, y1 = Math.max(...ys) + 20;
      const X = v => m.l + (x0 - v) / x0 * (W - m.l - m.r), Y = v => H - m.b - (v - y0) / (y1 - y0) * (H - m.t - m.b);
      let s = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Radiocarbon age of ${L.n} tree-ring samples against years before the eruption" style="font:600 21px var(--body)">`;
      for (let v = Math.ceil(y0 / 100) * 100; v < y1; v += 100) s += `<line x1="${m.l}" x2="${W - m.r}" y1="${Y(v)}" y2="${Y(v)}" stroke="rgba(14,35,52,.2)"/><text x="${m.l - 10}" y="${Y(v) + 7}" text-anchor="end">${fmt(v)}</text>`;
      for (let v = 0; v <= x0; v += 50) s += `<text x="${X(v)}" y="${H - m.b + 30}" text-anchor="middle">${v}</text>`;
      s += `<text x="${(m.l + W - m.r) / 2}" y="${H - 6}" text-anchor="middle">tree rings before the eruption</text><text x="${m.l}" y="${m.t + 4}" style="font-weight:700">radiocarbon age</text>`;
      s += L.pts.map(p => `<circle cx="${X(p[0]).toFixed(1)}" cy="${Y(p[1]).toFixed(1)}" r="5" fill="#E2581C" fill-opacity=".75"/>`).join('');
      $('#c-laacher').innerHTML = s + '</svg>';
    })();
    (() => {
      const W = 620, H = 300, m = { l: 20, r: 20 }, lo = -2.3, hi = 3.6, X = ma => m.l + (Math.log10(ma) - lo) / (hi - lo) * (W - m.l - m.r);
      let s = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Ages measured at the Hiawatha crater, from 11 to 2,767 million years, compared with the Younger Dryas at 0.013 million years" style="font:600 21px var(--body)">`;
      [[0.01, '10,000 yr'], [1, '1 million'], [100, '100 million'], [1000, '']].forEach(([v, t]) => s += `<line x1="${X(v)}" x2="${X(v)}" y1="60" y2="220" stroke="rgba(14,35,52,.2)"/><text x="${X(v)}" y="250" text-anchor="${v < 0.1 ? 'start' : 'middle'}">${t}</text>`);
      s += Hi.ages.map((a, i) => `<circle cx="${X(a).toFixed(1)}" cy="${80 + (i * 37 % 130)}" r="5" fill="#0B6FC2" fill-opacity=".45"/>`).join('');
      s += `<line x1="${X(0.01285)}" x2="${X(0.01285)}" y1="40" y2="220" stroke="#E2581C" stroke-width="6"/><text x="${X(0.01285) + 12}" y="34" fill="#B4410C" style="font-weight:700">Younger Dryas</text><text x="${X(58)}" y="34" text-anchor="middle" fill="#0B6FC2" style="font-weight:700">58 million</text><text x="${W / 2}" y="${H - 8}" text-anchor="middle">years ago</text>`;
      $('#c-hiawatha').innerHTML = s + '</svg>';
    })();

    const v = $('#verdict'), names = ['A flood of fresh water', 'A volcano', 'Something from space'], opts = ['Still a suspect', 'Cleared', 'Cannot tell from this'];
    const stand = ['Still the leading explanation. The flood route, and whether a flood was even needed, are open questions.', 'Mostly cleared as the single trigger because of the timing, though a few researchers argue volcanoes helped.', 'The Greenland crater is cleared: it is thousands of times too old. The wider impact idea has supporters, but most specialists reject it.'];
    const saved = JSON.parse(localStorage.getItem('yd-verdict') || '[]');
    v.innerHTML = `<h3>Your verdict</h3>${names.map((n, i) => `<div class="stack" style="gap:10px"><p><b>${n}</b></p><div class="chips" role="group" aria-label="${n}">${opts.map((o, j) => `<button type="button" data-s="${i}" data-o="${j}" aria-pressed="${saved[i] === j}">${o}</button>`).join('')}</div><p class="small" data-stand="${i}" hidden>Where the research stands: ${stand[i]}</p></div>`).join('')}
      <p class="says" id="verdict-says">Pick one for each suspect. Your choices stay on this device.</p>
      <div class="stack" id="verdict-next" hidden><p>Now make an AI argue against you. Copy this, attach the tables named under each suspect, and judge its answer:</p><pre id="verdict-prompt"></pre><button type="button" class="tag small sun" data-copy="#verdict-prompt">Copy the prompt</button></div>`;
    const done = () => {
      const pick = [0, 1, 2].map(i => { const b = $(`[data-s="${i}"][aria-pressed="true"]`, v); return b ? +b.dataset.o : null; });
      localStorage.setItem('yd-verdict', JSON.stringify(pick));
      if (pick.some(p => p == null)) return;
      $$('[data-stand]', v).forEach(e => e.hidden = false); $('#verdict-next').hidden = false;
      $('#verdict-says').textContent = 'Compare your verdict with where the research stands. Disagreeing is allowed, if you can say which evidence you are leaning on.';
      $('#verdict-prompt').textContent = `I think the cause of the Younger Dryas cold period was as follows. ${names.map((n, i) => `${n}: ${opts[pick[i]].toLowerCase()}.`).join(' ')} Using only the attached tables, argue the strongest case AGAINST my view. Quote the rows you rely on, and say what the tables cannot show.`;
    };
    v.addEventListener('click', e => { const b = e.target.closest('[data-s]'); if (!b) return; $$(`[data-s="${b.dataset.s}"]`, v).forEach(x => x.setAttribute('aria-pressed', x === b)); done(); });
    if (saved.length) done();
  }

  /* ---------- three places ---------- */
  function dossiers(c) {
    const host = $('#dossiers'); if (!host) return;
    const ok = c.okuzini.filter(u => u.total >= 100), nat = c.obsidian.filter(o => /^[0-7]$/.test(o.period));
    host.innerHTML = `<div class="stack" style="gap:clamp(40px,5vw,72px)">
      <article class="two"><div class="stack"><h3>Öküzini Cave, Turkey: what was for dinner</h3>
        <p>6,386 identified animal bones from a cave used by hunters for 7,000 years, up to the eve of the Younger Dryas. In the middle layers up to nine bones in ten are wild sheep and goat. In the top layers deer take a third of the menu. Deer like woodland; wild goats like open slopes. Is this the forest arriving? Look at the two deepest layers before you decide.</p>
        <p class="trap">Only the top four layers have their own dates. The rest are in order, deepest first, but not dated one by one. And nothing here dates to the Younger Dryas itself.</p>
        <p class="small"><code>dossiers/okuzini_bones.csv</code> · <code>dossiers/okuzini_by_layer.csv</code></p></div>
        <div class="stack wide"><p class="small"><b>Deer as a share of named bones, deepest (oldest) layer first</b></p>${bars(ok.map(u => [`Layer ${u.unit}`, u.deer, u.dated ? '#E2581C' : '#0B6FC2']), 45)}<div class="legend"><span><i style="color:#0B6FC2"></i>not dated on its own</span><span><i style="color:#E2581C"></i>dated: 14,450 to 13,650 years ago</span></div></div></article>
      <article class="two"><div class="stack"><h3>Shubayqa, Jordan: what the tools were doing</h3>
        <p>Under a microscope, the edge of a stone tool shows how it was used. At this pair of sites, spanning the Younger Dryas, cutting gives way to scraping, and after the cold a quarter of the tools were used for drilling.</p>
        <p class="trap">The files do not say how tools were picked for the microscope. The later sample includes 64 borers, which are drills by design. A change in what was sampled can look like a change in behaviour.</p>
        <p class="small"><code>dossiers/shubayqa_tool_use.csv</code> · <code>dossiers/shubayqa_by_phase.csv</code></p></div>
        <div class="stack wide">${c.shubayqa.slice(0, 3).map(s => `<p class="small"><b>${esc(s.culture === 'EPPNA' ? 'Early farmers’ era (after the cold)' : s.culture + (s.culture.startsWith('Late') ? ' (around the start of the cold)' : ' (before the cold)'))}</b>, ${s.n} tools</p>${bars([['cutting', s.cutting, '#0E2334'], ['scraping', s.scraping, '#0B6FC2'], ['drilling', s.drilling, '#E2581C']], 70)}`).join('')}</div></article>
      <article class="two"><div class="stack"><h3>Obsidian: how far a stone travelled</h3>
        <p>Obsidian is volcanic glass. Every volcano’s glass has its own chemistry, so a blade found in a village can be matched to the mountain it came from. Before and during the Younger Dryas a handful of sites had any. Afterwards, a hundred did, and some of it had travelled more than 1,000 km.</p>
        <p class="trap">The early periods rest on five or six sites. And more farming villages have been dug than hunters’ camps, so “more obsidian” is partly “more digging”.</p>
        <p class="small"><code>dossiers/obsidian_links.csv</code> · <code>dossiers/obsidian_by_period.csv</code></p></div>
        <div class="stack wide"><p class="small"><b>Sites with sourced obsidian, by period (oldest first)</b></p>${bars(nat.map(o => [o.label.split(' / ')[0], o.sites, o.vs === 'after' ? '#E2581C' : '#0B6FC2']), Math.max(...nat.map(o => o.sites)), '')}<p class="small"><b>Farthest journey, km</b></p>${bars(nat.map(o => [o.label.split(' / ')[0], o.max_km || 0, o.vs === 'after' ? '#E2581C' : '#0B6FC2']), 1200, '')}<div class="legend"><span><i style="color:#0B6FC2"></i>before or during the Younger Dryas</span><span><i style="color:#E2581C"></i>after</span></div></div></article></div>`;
  }

  /* ---------- questions where the quick answer is wrong ---------- */
  function challenge(qs) {
    const host = $('#challenge'); if (!host) return;
    host.innerHTML = `<div class="stack"><h3>Twelve questions where the quick answer is wrong</h3>
      <p>Put one to an AI assistant with the tables attached. Then open the two answers. Which one did it give?</p>
      <div class="tables" style="width:100%">${qs.map(q => `<details><summary><b>${esc(q.question)}</b><span class="meta">${esc(q.theme)}</span><span class="what">Needs: ${esc(q.tables)}</span></summary>
        <div class="inner"><p><b class="warm">The quick answer.</b> ${esc(q.careless_answer)}</p><p><b class="cold">A careful answer.</b> ${esc(q.careful_answer)}</p><p class="trap">${esc(q.trap)}</p></div></details>`).join('')}</div>
      <p class="small">Both answers are calculated from the tables by <code>scripts/build/build_challenge.py</code>, so the key cannot drift from the data. Full set: <code>classroom/ai_challenge/questions.csv</code>.</p></div>`;
  }

  /* ---------- investigations ---------- */
  function investigations() {
    const host = $('#inv'); if (!host) return;
    const I = [
      ['How do we know it happened, and where?', 'Plot five climate records from different continents. Which show the Younger Dryas, which show nothing, and which go the other way?', 'climate/climate_records.csv, climate/climate_100yr.csv', 'Read the column that says what “higher” means first. For half the records, up means colder or drier.'],
      ['Which thermometer do you trust?', 'For northern Europe, compare the Greenland temperature, the regional reconstruction, the pollen estimate and the local record. They disagree about the Younger Dryas.', 'region_timeline_100yr.csv', 'An average of many slow records is smooth by construction. An abrupt event can vanish from it.'],
      ['Did people leave?', 'Compare the density index with the steady-population index for four regions.', 'people/date_density_100yr.csv', 'A dip that is also in the steady-population curve was made by the dating method. And regions are dated because archaeologists dug there.'],
      ['Who stayed and who moved?', 'About 78% of sites in the northern Levant carry on into the cold; about 25% in northern Europe do. Did sites facing a bigger modelled change fare worse?', 'region_period_summary.csv, places/dated_sites_climate.csv', 'No date is not the same as no people.'],
      ['New tools for a new world?', 'Map warm-phase against cold-phase sites and their culture groups in Europe, or count spear point styles by county in the American south-east.', 'people/europe_late_palaeolithic_sites.csv, people/paleoindian_points_by_county.csv', 'Styles are often dated by assuming which period they belong to. The argument can go in a circle.'],
      ['Where did the giants go?', 'Compare dated bones of extinct and surviving animals through time in North America and Europe. Then check the Arctic mud: mammoth DNA is still there after the cold.', 'animals/megafauna_dates.csv, causes/arctic_edna_animals.csv', 'The last dated bone is never the last animal. Rare animals seem to vanish early because they have few dates.'],
      ['How fast did the coast move?', 'Combine sea level with drowned land for Doggerland, Sundaland or the Persian Gulf. When was land lost fastest? What did the Younger Dryas do to the rate?', 'land_and_sea/sea_level_100yr.csv, land_and_sea/drowned_land_100yr.csv', 'Near the old ice sheets the land itself rose and sank. And the sea-level curve here was built for teaching.'],
      ['Could the wild cereals cope?', 'Land that suited wild barley shrank by about a fifth in the Younger Dryas. Does that support the idea that scarcity pushed people to cultivate?', 'plants_and_prey/wild_ancestor_suitable_area.csv', 'The habitat model uses three numbers and ignores carbon dioxide, which was a third lower than today.'],
      ['How fast did farming spread?', 'Plot the date of the first farming village against its distance from Abu Hureyra and fit a line.', 'people/first_farming_sites.csv', 'A straight line hides the pauses at seas and mountains.'],
      ['Do stories remember?', 'About a third of 958 peoples have a flood story on record. Is that more common near drowned coasts?', 'stories/myth_groups.csv, stories/myth_motifs.csv', 'Peoples with more recorded stories have more of every motif. And stories cannot be dated.'],
      ['Which way did the water go?', 'Two exits, two sets of cores. Line up the freshwater signals against the start of the cold to the nearest century. Which came first?', 'causes/meltwater_series.csv, causes/meltwater_records.csv', 'Each core has its own clock, and the clocks can be 300 years out. “First” may be smaller than the error.'],
      ['Did the world burn?', 'If something from space set a continent alight, lake mud should be full of charcoal at 12,850. Is it? Everywhere, or in a few places?', 'causes/fire_charcoal_500yr.csv, causes/fire_sites.csv', 'Charcoal rises through the whole period as forests return. Compare the bump with the trend, and count the sites.']
    ];
    host.innerHTML = I.map(i => `<article><h3>${i[0]}</h3><p>${i[1]}</p><p class="files">${i[2].split(', ').join('<br>')}</p><details><summary>Open the trap</summary><p>${i[3]}</p></details></article>`).join('');
  }
})();
