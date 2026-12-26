/* What this search can hear: the lines planted in every slice of a recording, from data/heard.json, which
   tools/site.py writes from measure/whole.json. A slice's row holds, for each drift, a 1 for each strength that came
   back and a 0 for each that did not, faintest first. */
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
  const head = (text, scope) => {
    const e = el('th', text);
    e.scope = scope;
    return e;
  };
  const listed = (parts, last = 'and') =>
    parts.length < 2 ? parts.join('') : `${parts.slice(0, -1).join(', ')} ${last} ${parts[parts.length - 1]}`;
  /* The place of the faintest line that came back with every stronger one, or -1 where the strongest did not. */
  const faintest = (back) => (back.endsWith('1') ? back.lastIndexOf('0') + 1 : -1);
  const host = document.getElementById('heard');
  const GUTTER = 38;
  const CELL = 26;
  const HEAD = 16;
  const LESS = 9; // the strip under the cells that says where the receiver hears less
  const AXIS = 22;

  /* A gap's hatching: the page's own ground with lines across it, so that a gap is seen to be drawn. */
  function hatch() {
    const p = svg('pattern', {
      id: 'gap',
      width: 5,
      height: 5,
      patternUnits: 'userSpaceOnUse',
      patternTransform: 'rotate(45)',
    });
    p.append(svg('rect', { width: 5, height: 5, class: 'ground' }), svg('line', { x1: 0, y1: 0, x2: 0, y2: 5 }));
    const defs = svg('defs', {});
    defs.append(p);
    return defs;
  }

  /* The map, with slice `chosen` read out under it where one is. Gives the slice being read. */
  function draw(d, chosen, focused) {
    const n = d.slices.length;
    const drifts = d.drifts_hz_s.length;
    const W = Math.max(280, Math.floor(host.clientWidth || 800));
    const rows = Math.ceil((n * 3) / (W - GUTTER));
    const per = Math.ceil(n / rows);
    const pitch = (W - GUTTER) / per;
    const cells = drifts * (CELL + 2);
    const rowH = HEAD + cells + LESS + AXIS;
    const H = rows * rowH + (rows - 1) * 14;
    const top = d.slices[0][0] + d.slice_mhz / 2;
    const [low, high] = d.receiver.made_for_mhz;
    const less = [[0, low], d.receiver.filtered_mhz, [high, 1e9]];
    const root = svg('svg', {
      class: 'hears',
      viewBox: `0 0 ${W} ${H}`,
      width: W,
      height: H,
      role: 'slider',
      tabindex: '0',
      'aria-label':
        `The planted lines that came back in each of ${n} slices, at ${drifts} drifts. ` +
        'Two tables below give the counts.',
      'aria-valuemin': 0,
      'aria-valuemax': n - 1,
    });
    root.append(hatch());
    for (let r = 0; r < rows; r++) {
      const y0 = r * (rowH + 14);
      const from = r * per;
      const to = Math.min(n, from + per);
      const end = GUTTER + (to - from) * pitch;
      root.append(svg('text', { x: 0, y: y0 + 10 }, 'Hz/s'));
      for (let k = 0; k < drifts; k++) {
        const y = y0 + HEAD + k * (CELL + 2);
        root.append(svg('text', { x: 0, y: y + CELL / 2 + 4 }, d.drifts_hz_s[k]));
        root.append(svg('rect', { x: GUTTER, y, width: end - GUTTER, height: CELL, fill: 'url(#gap)' }));
        // neighbours of one colour are one mark, so that no seam shows between them
        for (let i = from, j; i < to; i = j) {
          const s = faintest(d.slices[i][1][k]);
          for (j = i + 1; j < to && faintest(d.slices[j][1][k]) === s; ) j++;
          if (s < 0) continue;
          const x = GUTTER + (i - from) * pitch;
          const width = (j - i) * pitch;
          root.append(svg('rect', { x: x.toFixed(2), y, width: width.toFixed(2), height: CELL, class: `s${s}` }));
        }
      }
      const f0 = top - from * d.slice_mhz;
      const f1 = top - to * d.slice_mhz;
      const place = (f) => GUTTER + ((f0 - f) / d.slice_mhz) * pitch;
      for (const [a, b] of less) {
        const x = place(Math.min(b, f0));
        const width = place(Math.max(a, f1)) - x;
        if (width > 0) {
          const at = { x: x.toFixed(1), y: y0 + HEAD + cells + 2, width: width.toFixed(1), height: 4, class: 'less' };
          root.append(svg('rect', at));
        }
      }
      const base = y0 + HEAD + cells + LESS;
      for (let f = Math.floor(f0 / 100) * 100; f > f1; f -= 100) {
        const x = place(f);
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
    const cursor = svg('g', { visibility: 'hidden' });
    for (const cls of ['halo', 'cursor'])
      cursor.append(svg('rect', { class: cls, width: Math.max(3, pitch).toFixed(2), height: cells - 2 }));
    root.append(cursor);
    const line = el('p', undefined, 'at-line');
    host.replaceChildren(root, line);
    const state = { at: -1 };
    const show = (i) => {
      state.at = i;
      cursor.setAttribute('visibility', i < 0 ? 'hidden' : 'visible');
      line.textContent = 'Point at a slice, or move along the map with the arrow keys, to read it.';
      if (i >= 0) {
        const r = Math.floor(i / per);
        cursor.setAttribute(
          'transform',
          `translate(${(GUTTER + (i - r * per) * pitch).toFixed(2)} ${r * (rowH + 14) + HEAD})`,
        );
        const [f, back] = d.slices[i];
        const said = back.map((b, k) => {
          const came = d.strengths.filter((_, j) => b[j] === '1');
          return `${came.length ? listed(came) : 'none'} at ${d.drifts_hz_s[k]} Hz/s`;
        });
        line.textContent =
          `Slice ${i}, ${(f + d.slice_mhz / 2).toFixed(1)} to ${(f - d.slice_mhz / 2).toFixed(1)} MHz. ` +
          `Strengths that came back: ${said.join('; ')}.`;
      }
      root.setAttribute('aria-valuenow', Math.max(0, i));
      root.setAttribute('aria-valuetext', line.textContent);
    };
    show(chosen);
    if (focused) root.focus();
    const point = (ev) => {
      const box = root.getBoundingClientRect();
      const x = ((ev.clientX - box.left) / box.width) * W - GUTTER;
      const r = Math.min(rows - 1, Math.max(0, Math.floor((((ev.clientY - box.top) / box.height) * H) / (rowH + 14))));
      const i = r * per + Math.floor(x / pitch);
      show(x >= 0 && i < Math.min(n, (r + 1) * per) ? i : -1);
    };
    root.addEventListener('pointermove', point);
    root.addEventListener('pointerdown', point);
    // a finger's reading stays when it lifts: only a mouse leaves
    root.addEventListener('pointerleave', (ev) => ev.pointerType === 'mouse' && show(-1));
    root.addEventListener('blur', () => show(-1));
    root.addEventListener('keydown', (ev) => {
      if (ev.altKey || ev.ctrlKey || ev.metaKey || ev.shiftKey) return;
      const to = {
        ArrowRight: state.at + 1,
        ArrowLeft: state.at - 1,
        ArrowDown: state.at + per,
        ArrowUp: state.at - per,
        Home: 0,
        End: n - 1,
      }[ev.key];
      if (to === undefined || to >= n || (to < 0 && state.at >= 0)) return;
      ev.preventDefault();
      show(Math.max(0, state.at < 0 && ev.key !== 'End' ? 0 : to));
    });
    return state;
  }

  function key(d) {
    const list = document.getElementById('heard-key');
    const add = (cls, words) => {
      const li = el('li');
      li.append(el('i', undefined, cls), document.createTextNode(words));
      list.append(li);
    };
    d.strengths.forEach((s, i) => {
      if (d.slices.some((row) => row[1].some((b) => faintest(b) === i))) add(`s${i}`, `strength ${s}`);
    });
    add('gap', `strength ${d.strengths[d.strengths.length - 1]} did not come back`);
    add('less', 'the receiver itself hears less');
  }

  function counts(d) {
    const above = el('tr');
    const drift = head('Drift', 'col');
    drift.rowSpan = 2;
    const strength = head('Strength', 'colgroup');
    strength.colSpan = d.strengths.length;
    above.append(drift, strength);
    const under = el('tr');
    under.append(...d.strengths.map((s) => head(s, 'col')));
    document.getElementById('counts-head').append(above, under);
    d.drifts_hz_s.forEach((hz, k) => {
      const tr = el('tr');
      tr.append(head(`${hz} Hz/s`, 'row'), ...d.found[k].map((v) => el('td', v)));
      document.getElementById('counts').append(tr);
    });
    const never = d.strengths.filter((_, i) => d.found.every((row) => row[i] === 0));
    const slow = d.drifts_hz_s.flatMap((hz, k) => (hz <= 0.2 ? [k] : []));
    const back = (s) => slow.reduce((sum, k) => sum + d.found[k][d.strengths.indexOf(s)], 0);
    const of = slow.length * d.slices.length;
    const most = d.strengths[d.strengths.length - 1];
    document.getElementById('counts-words').textContent =
      (never.length ? `No line of strength ${listed(never, 'or')} came back anywhere. ` : '') +
      `At the two slowest drifts ${back(d.watts.strength)} of ${of} lines of strength ${d.watts.strength} came back, ` +
      `and ${back(most)} of ${of} of strength ${most}. ` +
      `At this star, ${d.distance_ly} light years away, strength ${d.watts.strength} takes a transmitter of at least ` +
      `${d.watts.watts / 1e9} billion watts sending the same every way, and far less if it were aimed at us.`;
  }

  function deaf(d) {
    const { slices, lost, rows, touch, weaker } = d.deaf;
    const why = [
      [
        'crowded',
        'were found and struck, since something at their place held still, was a burst or stood beside the star too',
      ],
      [
        'not_followed',
        'came back when their own place was searched by itself, and would never have been looked at in the whole ' +
          'slice, where the search follows its 400 strongest hits and no more',
      ],
      ['faint', 'were too faint to find'],
    ];
    const all = Object.values(lost).reduce((a, b) => a + b, 0);
    document.getElementById('deaf-words').textContent =
      `In ${slices} of the ${d.slices.length} slices neither of the two strongest slow lines came back, strength ` +
      `${d.strengths[d.strengths.length - 1]} at ${listed(d.drifts_hz_s.filter((hz) => hz <= 0.2))} hertz a second. ` +
      'A signal that strong could stand there and this search would miss it. ' +
      `Of those ${all} lines, ${why
        .filter(([fate]) => lost[fate])
        .map(([fate, words]) => `${lost[fate]} ${words}`)
        .join('. Another ')}. ` +
      `In ${weaker} of the ${slices} a weaker slow line did come back.`;
    const hearing = d.slices.length - slices;
    document.getElementById('deaf-where').textContent =
      `${touch[0] === slices ? `All ${slices}` : `${touch[0]} of the ${slices}`} touch a band our own transmitters ` +
      `use. So do ${touch[1]} of the ${hearing} slices that hear, so the table says where they lie and is no proof ` +
      'of what fills them.';
    const body = document.getElementById('deaf');
    const run = ({ from, to }) => (from === to ? from : `${from}${to > from + 1 ? ' to' : ','} ${to}`);
    const edges = (x) => `${x.high_mhz} to ${x.low_mhz}`;
    for (const r of rows) {
      const tr = el('tr');
      tr.append(
        head(r.runs.map(edges).join(', '), 'row'),
        el('td', r.runs.map(run).join(', ')),
        el('td', r.bands.length ? r.bands.join('; ') : 'no transmitter on our list'),
      );
      body.append(tr);
    }
  }

  function receiver(d) {
    const mhz = (f) => f.toLocaleString('en-US');
    const [a, b] = d.receiver.filtered_mhz.map(mhz);
    const [low, high] = d.receiver.made_for_mhz.map(mhz);
    const item = document.getElementById('receiver');
    item.append(
      ` A filter in its receiver holds back ${a} to ${b} MHz, to keep radars out, and the receiver is made for ` +
        `${low} to ${high}. In the ${d.receiver.slices} slices outside that or in the filter, marked under the map, ` +
        'this says what the search can do and not what the telescope could hear.',
    );
  }

  fetch('/data/heard.json')
    .then((r) => r.json())
    .then((d) => {
      key(d);
      counts(d);
      deaf(d);
      receiver(d);
      let state = draw(d, -1, false);
      let width = window.innerWidth;
      window.addEventListener('resize', () => {
        if (window.innerWidth === width) return;
        width = window.innerWidth;
        const at = state.at;
        state = draw(d, at, host.contains(document.activeElement));
      });
    })
    .catch(() => {
      host.textContent = 'The measurement did not load. Reload the page to ask for it again.';
    });
})();
