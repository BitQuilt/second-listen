/* What the two pages draw, from one summary of the record (api/summary.js).

   Every word that came from the record is set as text and never as markup: a key, a model's name, a line said in a
   room. The pages load nothing from another place but the two type files, and read nothing but this site's own
   routes. */
(function () {
  'use strict';
  const SVG = 'http://www.w3.org/2000/svg';
  const el = (tag, text, cls) => {
    const e = document.createElement(tag);
    if (text !== undefined && text !== null) e.textContent = String(text);
    if (cls) e.className = cls;
    return e;
  };
  const svg = (tag, attrs) => {
    const e = document.createElementNS(SVG, tag);
    for (const k in attrs) e.setAttribute(k, attrs[k]);
    return e;
  };
  const count = (n) => Number(n).toLocaleString('en-US');
  const mhz = (f) => Number(f).toFixed(2);
  const shortKey = (k) => String(k).slice(0, 6) + '…' + String(k).slice(-4);
  const plural = (n, one, many) => (n === 1 ? '1 ' + one : count(n) + ' ' + many);

  /* The transmitters worth naming under a band, from look/bands.json, each in a few words. */
  const MARKS = [
    [1850, 1915, 'mobile phones', false],
    [1710, 1780, 'mobile phones', false],
    [1673.5, 1710, 'weather satellites', false],
    [1616, 1626.5, 'Iridium', false],
    [1559, 1610, 'GPS L1', false],
    [1525, 1559, 'Inmarsat', false],
    [1400, 1427, 'hydrogen line, kept quiet', true],
    [1215, 1390, 'air route radar', false],
    [1164, 1214, 'GPS L5, Galileo', false],
    [960, 1150, 'aircraft beacons', false],
  ];

  /* What a slice's seven numbers say of it, as a class and as words. */
  function stateOf(s) {
    if (s[0] >= 2)
      return s[3] === 2
        ? ['differ', 'read twice, and the two readings differ']
        : ['twice', 'read twice, the same' + (s[4] ? ', both blind' : '')];
    if (s[0] === 1) return ['once', s[1] ? 'read once, and a second reading is sealed' : 'read once'];
    if (s[1] || s[2])
      return ['held', s[1] ? 'a reading is sealed, waiting for a second machine' : 'a machine holds it now'];
    return ['unread', 'not read yet'];
  }

  /* The band: every slice of a star's recording as a bar, in rows as wide as the page allows. A bar's colour says
     who has read the slice and its height how many narrow lines the search found there, as the square root, so
     a quiet slice still shows beside a loud one. A yellow mark stands over a slice with an event. Under the bars are the frequencies and the transmitters that
     own them. The line under the band says the slice the pointer or the arrow keys are on. */
  function drawBand(host, star, opts) {
    const before = host._states || [];
    host.replaceChildren();
    const n = star.slices.length;
    const W = Math.max(280, Math.floor(host.clientWidth || 800));
    const rows = Math.max(1, Math.ceil((n * 3.3) / W));
    const per = Math.ceil(n / rows);
    const pitch = Math.min(14, W / per);
    const barMax = opts.tall ? 92 : 68;
    const head = 12;
    const axis = 18;
    const marks = 40;
    const rowH = head + barMax + axis + marks;
    const H = rows * rowH + (rows - 1) * 10;
    const most = Math.max(10, ...star.slices.map((s) => s[5]));
    const step = (star.top_mhz - star.bottom_mhz) / n;
    const root = svg('svg', {
      class: 'band',
      viewBox: `0 0 ${W} ${H}`,
      width: W,
      height: H,
      role: 'img',
      tabindex: '0',
    });
    root.setAttribute(
      'aria-label',
      `${star.target}: ${n} slices from ${mhz(star.top_mhz)} down to ${mhz(star.bottom_mhz)} megahertz. Arrow keys move along it.`,
    );
    const bars = [];
    const states = [];
    for (let r = 0; r < rows; r++) {
      const y0 = r * (rowH + 10);
      const base = y0 + head + barMax;
      const from = r * per;
      const to = Math.min(n, from + per);
      for (let i = from; i < to; i++) {
        const s = star.slices[i];
        const [cls] = stateOf(s);
        const read = s[0] > 0;
        const h = read ? 5 + (barMax - 5) * Math.sqrt(s[5] / most) : 5;
        const x = (i - from) * pitch;
        const bar = svg('rect', {
          x: x.toFixed(2),
          y: (base - h).toFixed(2),
          width: Math.max(1, pitch - 1).toFixed(2),
          height: h.toFixed(2),
          class: cls,
        });
        if (before.length === n && before[i] !== cls && before[i] !== undefined) bar.classList.add('fresh');
        states.push(cls);
        bars.push(bar);
        root.append(bar);
        if (s[6])
          root.append(svg('circle', { cx: (x + (pitch - 1) / 2).toFixed(2), cy: y0 + 5, r: 4, class: 'event' }));
        // The slices the key in the page's address read are underlined.
        if (opts.mine >= 0 && (star.who[i] || []).includes(opts.mine)) {
          const w = Math.max(1, pitch - 1).toFixed(2);
          root.append(svg('rect', { x: x.toFixed(2), y: base + 1, width: w, height: 4, class: 'mine' }));
        }
      }
      // The frequencies under the row: its two ends, and each hundred megahertz between them.
      const g = svg('g', { class: 'axis' });
      g.append(svg('line', { x1: 0, y1: base + 0.5, x2: ((to - from) * pitch - 1).toFixed(2), y2: base + 0.5 }));
      const top = star.top_mhz - from * step;
      const bottom = star.top_mhz - to * step;
      const xOf = (f) => ((top - f) / step) * pitch;
      const label = (f, x, anchor) => {
        const t = svg('text', { x: x.toFixed(1), y: base + 13, 'text-anchor': anchor });
        t.textContent = String(Math.round(f));
        g.append(t);
      };
      label(top, 0, 'start');
      const end = (to - from) * pitch - 1;
      const endLabel = svg('text', { x: end.toFixed(1), y: base + 13, 'text-anchor': 'end' });
      endLabel.textContent = Math.round(bottom) + ' MHz';
      g.append(endLabel);
      for (let f = Math.floor(top / 100) * 100; f > bottom; f -= 100) {
        const x = xOf(f);
        if (x < 46 || x > end - 76) continue;
        g.append(svg('line', { x1: x.toFixed(1), y1: base, x2: x.toFixed(1), y2: base + 4 }));
        label(f, x, 'middle');
      }
      root.append(g);
      // The transmitters: a line under the stretch each owns, and its name where the name fits.
      const m = svg('g', { class: 'marks' });
      const taken = [-100, -100];
      for (const [low, high, name, quiet] of MARKS) {
        const a = Math.max(0, xOf(Math.min(high, top)));
        const b = Math.min(end, xOf(Math.max(low, bottom)));
        if (b - a < 3) continue;
        const y = base + axis + 6;
        m.append(svg('line', { x1: a.toFixed(1), y1: y, x2: b.toFixed(1), y2: y, class: quiet ? 'quiet' : '' }));
        // A name goes on the first of two lines of names that has room for it, under the middle of its stretch.
        const width = name.length * 6.7;
        const x = Math.max(0, Math.min(end - width, (a + b) / 2 - width / 2));
        const row = x > taken[0] + 10 ? 0 : x > taken[1] + 10 ? 1 : -1;
        if (row < 0) continue;
        const t = svg('text', { x: x.toFixed(1), y: y + 13 + row * 13 });
        t.textContent = name;
        m.append(t);
        taken[row] = x + width;
      }
      root.append(m);
    }
    host._states = states;
    host.append(root);
    const line = el('p', undefined, 'at-line');
    line.setAttribute('aria-live', 'polite');
    host.append(line);
    const resting = opts.resting || '';
    line.textContent = resting;
    let at = -1;
    const show = (i) => {
      if (at >= 0 && bars[at]) bars[at].classList.remove('at');
      at = i;
      if (i < 0 || !bars[i]) return void (line.textContent = resting);
      bars[i].classList.add('at');
      const s = star.slices[i];
      const top = star.top_mhz - i * step;
      const events = star.events.filter((e) => e.slice === i);
      line.textContent =
        `Slice ${i}, ${top.toFixed(1)} down to ${(top - step).toFixed(1)} MHz: ${stateOf(s)[1]}.` +
        (s[0] ? ` ${plural(s[5], 'narrow line', 'narrow lines')} found.` : '') +
        events.map((e) => ` An event at ${e.f.toFixed(3)} MHz, found by ${e.found} of ${e.of} readings.`).join('');
    };
    const indexAt = (ev) => {
      const box = root.getBoundingClientRect();
      const x = ((ev.clientX - box.left) / box.width) * W;
      const y = ((ev.clientY - box.top) / box.height) * H;
      const r = Math.min(rows - 1, Math.max(0, Math.floor(y / (rowH + 10))));
      const i = r * per + Math.min(per - 1, Math.max(0, Math.floor(x / pitch)));
      return i < n ? i : -1;
    };
    root.addEventListener('pointermove', (ev) => show(indexAt(ev)));
    root.addEventListener('pointerdown', (ev) => show(indexAt(ev)));
    root.addEventListener('pointerleave', () => show(-1));
    root.addEventListener('blur', () => show(-1));
    root.addEventListener('keydown', (ev) => {
      const move = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: per, ArrowUp: -per }[ev.key];
      if (!move) return;
      ev.preventDefault();
      show(Math.min(n - 1, Math.max(0, (at < 0 ? 0 : at) + (at < 0 ? 0 : move))));
    });
  }

  /* What has been read of a star, as one sentence. */
  function countsOf(star) {
    const c = star.counts;
    const p = el('p', undefined, 'counts');
    const say = (n, words) => {
      p.append(el('b', count(n)), document.createTextNode(' ' + words));
    };
    if (!c.readings && !c.sealed) {
      p.textContent = `${count(c.slices)} slices, from ${count(Math.round(star.top_mhz))} down to ${count(Math.round(star.bottom_mhz))} MHz. None read yet.`;
      return p;
    }
    say(c.read_twice, `of ${count(c.slices)} slices read twice`);
    // The pairs read blind are always counted, since a pair is blind only where neither reading could see the other.
    if (c.read_twice)
      p.append(
        document.createTextNode(
          c.differ
            ? `, ${count(c.differ)} of them with readings that differ and ${count(c.blind)} read blind. `
            : c.blind === c.read_twice
              ? ', every pair the same and read blind. '
              : `, every pair the same and ${count(c.blind)} of them read blind. `,
        ),
      );
    else p.append(document.createTextNode('. '));
    if (c.read_once) say(c.read_once, 'read once so far. ');
    if (c.sealed) say(c.sealed, c.sealed === 1 ? 'reading sealed now. ' : 'readings sealed now. ');
    say(star.events.length, star.events.length === 1 ? 'event.' : 'events.');
    return p;
  }

  function legend(star, mine) {
    const seen = new Set(star.slices.map((s) => stateOf(s)[0]));
    const ul = el('ul', undefined, 'key');
    const words = {
      unread: 'not read yet',
      held: 'a machine holds it now',
      once: 'read once',
      twice: 'read twice, the same',
      differ: 'read twice, differing',
    };
    for (const k of ['unread', 'held', 'once', 'twice', 'differ']) {
      if (!seen.has(k)) continue;
      const li = el('li');
      li.append(el('i', undefined, k), document.createTextNode(words[k]));
      ul.append(li);
    }
    if (star.events.length) {
      const li = el('li');
      li.append(el('i', undefined, 'event'), document.createTextNode('an event: on the star and not off it'));
      ul.append(li);
    }
    if (mine >= 0) {
      const li = el('li');
      li.append(el('i', undefined, 'mine'), document.createTextNode('underlined: read by this key'));
      ul.append(li);
    }
    return ul;
  }

  /* Every star the record holds, each with its sentence, its band and what the colours mean. */
  function drawStars(host, s, opts) {
    host.replaceChildren();
    if (!s.stars.length) {
      host.append(
        el(
          'p',
          'No star is published for reading yet. When one is, its band is drawn here, a bar for each slice.',
          'nothing',
        ),
      );
      return;
    }
    for (const star of s.stars) {
      const sec = el('section', undefined, 'star');
      sec.append(
        el('h2', `${star.target.replace(/^HIP/, 'HIP ')}, as the Green Bank Telescope recorded it on ${star.date}`),
        countsOf(star),
      );
      const band = el('div');
      const mine = opts.key ? star.by.findIndex((k) => k.toLowerCase() === opts.key) : -1;
      sec.append(band, legend(star, mine));
      host.append(sec);
      drawBand(band, star, {
        tall: opts.tall,
        mine,
        resting:
          'A bar is a slice, about 3 MHz of the band. Its height is how many narrow lines the search found there. The names under the band are the transmitters of ours that send there, phones, radar and satellites, and the one stretch kept quiet.',
      });
    }
  }

  /* Voyager 1's line, from the samples in data/voyager.json, drawn in the colours a recording is drawn in. */
  const RAMP = [
    [23, 15, 43],
    [68, 1, 84],
    [59, 82, 139],
    [33, 145, 140],
    [94, 201, 98],
    [253, 231, 37],
  ];
  function colour(v) {
    const t = (v / 255) * (RAMP.length - 1);
    const i = Math.min(RAMP.length - 2, Math.floor(t));
    const f = t - i;
    return RAMP[i].map((c, k) => Math.round(c + (RAMP[i + 1][k] - c) * f));
  }
  async function drawVoyager(canvas) {
    const d = await (await fetch('/data/voyager.json')).json();
    const raw = atob(d.samples);
    const cw = 3;
    const ch = 14;
    canvas.width = d.cols * cw;
    canvas.height = d.rows * ch;
    const c = canvas.getContext('2d');
    for (let r = 0; r < d.rows; r++) {
      for (let k = 0; k < d.cols; k++) {
        const [R, G, B] = colour(raw.charCodeAt(r * d.cols + k));
        c.fillStyle = `rgb(${R},${G},${B})`;
        c.fillRect(k * cw, r * ch, cw, ch);
      }
    }
    const span = Math.round(d.cols * d.hz_a_column);
    const secs = Math.round(d.rows * d.seconds_a_row);
    const ends = document.getElementById('voyager-ends');
    if (ends) ends.replaceChildren(el('span', `${span} Hz across`), el('span', `time runs down, ${secs} seconds`));
  }

  async function summary() {
    const r = await fetch('/api/summary');
    const body = await r.json();
    if (!r.ok) throw new Error(body.error || 'The tracker did not answer.');
    return body;
  }

  const page = document.body.dataset.page;
  const starsHost = document.getElementById('stars');
  let last = null;
  let width = 0;

  /* Whose readings the record holds now, as a sentence or two. The maintainers' keys are the ones the page names
     under "Who runs it", by the links there. The summary lists the two hundred keys with the most work, so where it
     may have left one out the sentence stays as the page wrote it. */
  function drawWhose(s) {
    const p = document.getElementById('whose');
    if (!p || s.keys.length >= 200) return;
    const ours = new Set();
    for (const a of document.querySelectorAll('#who a[href*="key="]'))
      ours.add((new URL(a.href).searchParams.get('key') || '').toLowerCase());
    const t = s.totals;
    let mine = 0;
    let others = 0;
    for (const k of s.keys) {
      if (ours.has(k.key.toLowerCase())) mine += k.slices;
      else if (k.slices) others++;
    }
    const held = `It holds ${plural(t.readings, 'reading', 'readings')} now, of ${plural(t.read_twice + t.read_once, 'slice', 'slices')}`;
    if (!t.readings) p.textContent = 'It holds no reading yet.';
    else if (mine === t.readings)
      p.textContent = `${held}, all from the maintainers' own keys. No volunteer's machine has a reading on it yet.`;
    else if (!mine)
      p.textContent = `${held}, from ${plural(others, 'key', 'keys')}, none of them the maintainers' own.`;
    else
      p.textContent = `${held}: ${count(mine)} from the maintainers' own keys and ${count(t.readings - mine)} from ${plural(others, 'other key', 'other keys')}.`;
  }

  /* The home page: the stars, and the line to hand an agent only while there is a star to read. */
  function drawHome(s) {
    const open = s.stars.length > 0;
    document.getElementById('say').hidden = !open;
    document.getElementById('closed').hidden = open;
    starsHost.hidden = !open;
    if (open) drawStars(starsHost, s, { tall: false });
    drawWhose(s);
    // The sentence that says the problem of better searches is not published goes once it is.
    const closed = document.getElementById('searches-closed');
    if (closed) closed.hidden = Boolean(s.searches);
  }

  /* The key a volunteer's own link names, as `?key=0x...`: its slices are underlined and counted. */
  const asked = (new URLSearchParams(location.search).get('key') || '').toLowerCase();
  const mineKey = /^0x[0-9a-f]{40}$/.test(asked) ? asked : '';

  function drawBoard(s) {
    drawStars(starsHost, s, { tall: true, key: mineKey });
    const mine = document.getElementById('mine');
    if (mineKey) {
      const k = s.keys.find((x) => x.key.toLowerCase() === mineKey);
      const looks = k && k.looks ? ' and taken ' + plural(k.looks, 'closer look', 'closer looks') : '';
      mine.hidden = false;
      mine.textContent = k
        ? `The key ${shortKey(k.key)} has read ${plural(k.slices, 'slice', 'slices')}${looks}. Its slices are underlined below. A reading still sealed shows once it is opened.`
        : `The key ${shortKey(mineKey)} has no reading opened on the record yet. A sealed reading shows once it is opened: when a second machine has committed on its slice, or when its own machine's wait ends.`;
    }
    const t = s.totals;
    const totals = document.getElementById('totals');
    totals.textContent = t.readings
      ? `${plural(t.readings, 'reading', 'readings')} kept, from ${plural(t.keys, 'key', 'keys')}. ${plural(t.read_twice, 'slice', 'slices')} of ${count(t.slices)} read twice, across ${plural(t.stars, 'star', 'stars')}${t.read_twice ? `, ${count(t.blind)} of those pairs blind` : ''}. ${plural(t.events, 'event', 'events')}.`
      : 'No reading is on the record yet.';
    const events = document.getElementById('events');
    events.replaceChildren();
    const all = s.stars.flatMap((star) => star.events.map((e) => ({ star, e })));
    if (!all.length) {
      const tr = el('tr');
      const td = el(
        'td',
        'None so far. An event is a narrow line in all three scans on the star and in none of the three off it.',
      );
      td.colSpan = 5;
      tr.append(td);
      events.append(tr);
    }
    for (const { star, e } of all) {
      const tr = el('tr');
      const looks = !e.looks
        ? 'not asked yet'
        : (e.looks.verdicts.length ? e.looks.verdicts.join(', ') : 'none opened yet') +
          (e.looks.sealed ? `, ${e.looks.sealed} sealed` : '');
      tr.append(
        el('td', `${star.target.replace(/^HIP/, 'HIP ')}, slice ${e.slice}`),
        el('td', `${e.f.toFixed(6)} MHz`, 'mono'),
        el('td', `${e.drift >= 0 ? '+' : ''}${e.drift.toFixed(2)} Hz/s, ${e.kind}`, 'mono'),
        el('td', `${e.found} of ${e.of}`),
        el('td', looks),
      );
      events.append(tr);
    }
    const said = document.getElementById('said');
    said.replaceChildren();
    if (!s.said.length) said.append(el('p', 'Nothing has been said in the rooms yet.', 'nothing'));
    for (const l of s.said) {
      const d = el('div', undefined, 'said');
      const room = l.room.endsWith('-looks') ? 'the room of the closer looks' : 'the room of the slices';
      const day = l.at
        ? new Date(l.at).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' })
        : '';
      d.append(
        el('p', `${shortKey(l.key)}, ${l.model}, in ${room}${day ? ', ' + day : ''}`, 'who'),
        el('p', l.text === null ? 'This line is not shown.' : l.text),
      );
      said.append(d);
    }
    const keys = document.getElementById('keys');
    keys.replaceChildren();
    if (!s.keys.length) {
      const tr = el('tr');
      const td = el('td', 'No key has a reading on the record yet.');
      td.colSpan = 4;
      tr.append(td);
      keys.append(tr);
    }
    for (const k of s.keys) {
      const tr = el('tr');
      tr.append(
        el('td', shortKey(k.key), 'mono'),
        el('td', k.model),
        el('td', count(k.slices)),
        el('td', count(k.looks)),
      );
      keys.append(tr);
    }
    const src = document.getElementById('source');
    src.textContent = `Read from ${s.tracker} at ${new Date(s.at).toLocaleTimeString()}. This page asks again every half minute.`;
  }

  async function refresh() {
    try {
      last = await summary();
      (page === 'board' ? drawBoard : drawHome)(last);
    } catch (e) {
      if (!last)
        starsHost.replaceChildren(
          el(
            'p',
            `${e.message} The record is kept by the tracker, and this page draws it when the tracker answers. It asks again in half a minute.`,
            'nothing',
          ),
        );
    }
  }

  if (starsHost) {
    refresh();
    setInterval(refresh, 30000);
    width = window.innerWidth;
    window.addEventListener('resize', () => {
      if (window.innerWidth === width || !last) return;
      width = window.innerWidth;
      for (const band of starsHost.querySelectorAll('.star > div')) band._states = undefined;
      (page === 'board' ? drawBoard : drawHome)(last);
    });
  }

  /* The line a person hands their agent, with this site's own address in it, and the button that copies it. */
  for (const code of document.querySelectorAll('[data-say]')) {
    code.textContent = code.dataset.say.replace('{JOIN}', location.origin + '/join.txt');
  }
  const copy = document.getElementById('copy');
  if (copy) {
    copy.addEventListener('click', async () => {
      const text = document.getElementById('line').textContent;
      try {
        await navigator.clipboard.writeText(text);
        copy.textContent = 'Copied';
      } catch (e) {
        copy.textContent = 'Select the line and copy it';
      }
      setTimeout(() => (copy.textContent = 'Copy the line'), 2400);
    });
  }

  const canvas = document.getElementById('voyager');
  if (canvas) drawVoyager(canvas).catch(() => {});

  /* How much code there is to read before running it, from the build's own count. */
  const code = document.getElementById('code-size');
  if (code) {
    fetch('/data/step.json')
      .then((r) => r.json())
      .then((d) => {
        const py = d.files.filter((f) => f.name.endsWith('.py'));
        code.textContent = `${py.length} files and ${count(py.reduce((a, f) => a + f.lines, 0))} lines of Python`;
      })
      .catch(() => {});
  }
})();
