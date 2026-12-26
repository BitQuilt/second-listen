/* What this search can hear: the lines planted in every slice of a recording, from data/heard.json, which
   tools/site.py writes from measure/whole.json. A slice's row holds, for each drift, the place in `strengths` of the
   faintest line that came back with every stronger one, or -1 where not even the strongest did. */
(function () {
  'use strict';
  const SVG = 'http://www.w3.org/2000/svg';
  const el = (tag, text, cls) => {
    const e = document.createElement(tag);
    if (text !== undefined) e.textContent = String(text);
    if (cls) e.className = cls;
    return e;
  };
  const svg = (tag, attrs, text) => {
    const e = document.createElementNS(SVG, tag);
    for (const k in attrs) e.setAttribute(k, attrs[k]);
    if (text !== undefined) e.textContent = String(text);
    return e;
  };
  const host = document.getElementById('heard');
  const GUTTER = 38;
  const CELL = 26;
  const HEAD = 16;
  const AXIS = 22;

  function draw(d) {
    const n = d.slices.length;
    const drifts = d.drifts_hz_s.length;
    const W = Math.max(280, Math.floor(host.clientWidth || 800));
    const rows = Math.ceil((n * 3) / (W - GUTTER));
    const per = Math.ceil(n / rows);
    const pitch = (W - GUTTER) / per;
    const rowH = HEAD + drifts * (CELL + 2) + AXIS;
    const H = rows * rowH + (rows - 1) * 14;
    const top = d.slices[0][0] + d.slice_mhz / 2;
    const root = svg('svg', {
      class: 'hears',
      viewBox: `0 0 ${W} ${H}`,
      width: W,
      height: H,
      role: 'img',
      tabindex: '0',
    });
    root.setAttribute(
      'aria-label',
      `${n} slices of the band by ${drifts} drifts. Arrow keys move along the slices. ` +
        'The table below gives the counts.',
    );
    for (let r = 0; r < rows; r++) {
      const y0 = r * (rowH + 14);
      const from = r * per;
      const to = Math.min(n, from + per);
      const end = GUTTER + (to - from) * pitch;
      root.append(svg('text', { x: 0, y: y0 + 10 }, 'Hz/s'));
      for (let k = 0; k < drifts; k++) {
        const y = y0 + HEAD + k * (CELL + 2);
        root.append(svg('text', { x: 0, y: y + CELL / 2 + 4 }, d.drifts_hz_s[k]));
        root.append(svg('rect', { x: GUTTER, y, width: end - GUTTER, height: CELL, class: 'none' }));
        for (let i = from; i < to; i++) {
          const s = d.slices[i][1][k];
          if (s < 0) continue;
          const x = GUTTER + (i - from) * pitch;
          root.append(
            svg('rect', { x: x.toFixed(2), y, width: (pitch + 0.15).toFixed(2), height: CELL, class: `s${s}` }),
          );
        }
      }
      const base = y0 + HEAD + drifts * (CELL + 2);
      const f0 = top - from * d.slice_mhz;
      const f1 = top - to * d.slice_mhz;
      for (let f = Math.floor(f0 / 100) * 100; f > f1; f -= 100) {
        const x = GUTTER + ((f0 - f) / d.slice_mhz) * pitch;
        root.append(svg('line', { x1: x.toFixed(1), y1: base, x2: x.toFixed(1), y2: base + 5 }));
        const at = Math.min(W - 34, Math.max(GUTTER + 16, x));
        root.append(
          svg(
            'text',
            { x: at.toFixed(1), y: base + 17, 'text-anchor': 'middle' },
            `${f}${at === x && x < GUTTER + 120 && r === 0 ? ' MHz' : ''}`,
          ),
        );
      }
    }
    const cursor = svg('rect', {
      class: 'cursor',
      width: Math.max(3, pitch).toFixed(2),
      height: drifts * (CELL + 2) - 2,
    });
    cursor.setAttribute('visibility', 'hidden');
    root.append(cursor);
    const line = el('p', undefined, 'at-line');
    line.setAttribute('aria-live', 'polite');
    host.replaceChildren(root, line);
    let at = -1;
    const show = (i) => {
      at = i;
      cursor.setAttribute('visibility', i < 0 ? 'hidden' : 'visible');
      if (i < 0) return void (line.textContent = 'Point at a slice, or move along it with the arrow keys, to read it.');
      const r = Math.floor(i / per);
      cursor.setAttribute('x', (GUTTER + (i - r * per) * pitch).toFixed(2));
      cursor.setAttribute('y', r * (rowH + 14) + HEAD);
      const f = d.slices[i][0];
      const said = d.slices[i][1].map(
        (s, k) => `${d.drifts_hz_s[k]} Hz/s: ${s < 0 ? 'nothing' : 'strength ' + d.strengths[s]}`,
      );
      line.textContent =
        `Slice ${i}, ${(f + d.slice_mhz / 2).toFixed(1)} down to ${(f - d.slice_mhz / 2).toFixed(1)} MHz. ` +
        `Faintest found at ${said.join(', ')}.`;
    };
    show(-1);
    const point = (ev) => {
      const box = root.getBoundingClientRect();
      const x = ((ev.clientX - box.left) / box.width) * W - GUTTER;
      const r = Math.min(rows - 1, Math.max(0, Math.floor((((ev.clientY - box.top) / box.height) * H) / (rowH + 14))));
      const i = r * per + Math.floor(x / pitch);
      show(x >= 0 && i < Math.min(n, (r + 1) * per) ? i : -1);
    };
    root.addEventListener('pointermove', point);
    root.addEventListener('pointerdown', point);
    root.addEventListener('pointerleave', () => show(-1));
    root.addEventListener('blur', () => show(-1));
    root.addEventListener('keydown', (ev) => {
      const move = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: per, ArrowUp: -per }[ev.key];
      if (!move) return;
      ev.preventDefault();
      show(at < 0 ? 0 : Math.min(n - 1, Math.max(0, at + move)));
    });
  }

  function words(d) {
    const key = document.getElementById('heard-key');
    d.strengths.forEach((s, i) => {
      if (!d.slices.some((row) => row[1].includes(i))) return;
      const li = el('li');
      li.append(el('i', undefined, `s${i}`), document.createTextNode(`strength ${s}`));
      key.append(li);
    });
    const none = el('li');
    none.append(
      el('i', undefined, 'none'),
      document.createTextNode(`nothing up to ${d.strengths[d.strengths.length - 1]}`),
    );
    key.append(none);

    const listed = d.deaf_rows.every((r) => r.bands.length);
    document.getElementById('deaf-words').textContent =
      `In ${d.deaf} of the ${d.slices.length} slices neither of the two strongest slow lines came back. ` +
      'A signal of that strength could be there and this search would not know. ' +
      `${listed ? 'Each lies' : 'Most lie'} in a band our own transmitters use.`;
    const deaf = document.getElementById('deaf');
    for (const r of d.deaf_rows) {
      const tr = el('tr');
      tr.append(
        el('td', `${r.high_mhz.toFixed(0)} to ${r.low_mhz.toFixed(0)}`, 'run'),
        el('td', r.from === r.to ? r.from : `${r.from} to ${r.to}`, 'run'),
        el('td', r.bands.length ? r.bands.join('; ') : 'no transmitter on our list'),
      );
      deaf.append(tr);
    }

    const head = el('tr');
    head.append(el('th', 'Drift'), ...d.strengths.map((s) => el('th', `Strength ${s}`)));
    document.getElementById('counts-head').append(head);
    d.drifts_hz_s.forEach((drift, k) => {
      const tr = el('tr');
      tr.append(el('td', `${drift} Hz/s`), ...d.found[k].map((v) => el('td', v)));
      document.getElementById('counts').append(tr);
    });
    document.getElementById('watts').textContent =
      `At this star, ${d.distance_ly} light years away, a line of strength ${d.watts.strength} would take a ` +
      `transmitter radiating about ${d.watts.terawatts} terawatts if it sent the same in every direction, ` +
      'and far less if it were aimed at us.';
  }

  fetch('/data/heard.json')
    .then((r) => r.json())
    .then((d) => {
      words(d);
      draw(d);
      let width = window.innerWidth;
      window.addEventListener('resize', () => {
        if (window.innerWidth === width) return;
        width = window.innerWidth;
        draw(d);
      });
    })
    .catch(() => {
      host.textContent = 'The measurement did not load. Reload the page to ask for it again.';
    });
})();
