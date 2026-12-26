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

  /* What a planted line's strength stands for, from data/limits.json, which tools/site.py writes from
     measure/limits.py. It is asked for only once the record holds a reading of the new kind. */
  let limits = null;
  let limitsAsked = false;
  const strengthAt = (i) =>
    limits && limits.strengths && limits.strengths[i] !== undefined ? limits.strengths[i] : null;
  /* A power in watts as a person reads it: 1.3 terawatts. */
  function watts(w) {
    const units = [
      [1e18, 'million terawatts'],
      [1e15, 'thousand terawatts'],
      [1e12, 'terawatts'],
      [1e9, 'gigawatts'],
      [1e6, 'megawatts'],
    ];
    for (const [size, name] of units) if (w >= size) return `${Number((w / size).toPrecision(2))} ${name}`;
    return `${count(Math.round(w))} watts`;
  }
  const shortName = (name) => String(name).slice(0, 13) + '…' + String(name).slice(-6);
  /* What a slice read the new way says of its planted lines and of the hits it could not judge, as words. */
  function plantedWords(k) {
    const [found, planted, crowded, unjudged] = k;
    const back = found.reduce((a, n) => a + n, 0);
    const faintest = strengthAt(found.findIndex((n) => n > 0));
    let words = back
      ? ` ${count(back)} of its ${count(planted)} planted lines came back` +
        (faintest === null ? '.' : `, the faintest at strength ${faintest}.`)
      : ` None of its ${count(planted)} planted lines came back.`;
    if (crowded) words += ` ${count(crowded)} crowded: never events, and its full product does not say of which kind.`;
    if (unjudged) words += ` ${count(unjudged)} unjudged: they could have been events, so there may be more here.`;
    return words;
  }

  /* The transmitters worth naming under a band, from look/bands.json, each in a few words. */
  const MARKS = [
    [1850, 1915, 'mobile phones', false],
    [1710, 1780, 'mobile phones', false],
    [1673.5, 1710, 'weather satellites', false],
    [1616, 1626.5, 'Iridium', false],
    [1559, 1592, 'GPS L1', false],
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
    // Where nothing is read every bar is at its lowest, and the room the tall ones need is not kept.
    const barMax = star.slices.some((s) => s[0] > 0) ? (opts.tall ? 92 : 68) : 8;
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
        (star.planted && star.planted[i] ? plantedWords(star.planted[i]) : '') +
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
      p.textContent = `${count(c.slices)} slices, from ${count(Math.round(star.top_mhz))} down to ${count(Math.round(star.bottom_mhz))} MHz. None is read yet, so the next machine to join reads the first.`;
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

  /* A star read the new way: what a planted line is, the planted lines found at each strength over the slices read
     so far, and the transmitter's power each strength stands for at the star. On the board, every such slice with
     the names of its product and its source, each a link to the tracker's own copy. */
  function plantedOf(star, s, opts) {
    const r = star.reading;
    const box = el('div', undefined, 'planted');
    const lines = star.planted.find((k) => k);
    const total = lines ? lines[1] : 0;
    const each = r.found.length ? total / r.found.length : 0;
    box.append(
      el('h3', 'Planted lines'),
      el(
        'p',
        `A planted line is an artificial narrow line added to a slice's own recording as it is read: ${count(total)} to a slice, ` +
          `${count(each)} at each of ${count(r.found.length)} strengths, the same on every machine. A slice's "nothing found" is to be read ` +
          'against them: it says that nothing as strong as the planted lines that came back was there. It says nothing of a fainter line, and nothing at all where no planted line came back. In a crowded slice, of some four hundred hits or more, the number is too kind: each search follows only its 400 strongest hits there, and a planted line is searched for in a piece of its own.',
      ),
    );
    const key = String(star.target).replace(/\s+/g, '').toUpperCase();
    const at = limits && limits.stars ? limits.stars[key] : null;
    const table = el('table', undefined, 'plain');
    const head = el('tr');
    head.append(
      el('th', 'Strength'),
      el('th', `Found again, in ${plural(r.slices, 'slice', 'slices')} read so far`),
      el('th', 'A transmitter at the star, radiating equally every way'),
    );
    const thead = el('thead');
    thead.append(head);
    const body = el('tbody');
    r.found.forEach((n, i) => {
      const tr = el('tr');
      const strength = strengthAt(i);
      const limit = at && at.limits[i] ? at.limits[i] : null;
      tr.append(
        el(
          'td',
          strength === null
            ? `the ${['first', 'second', 'third', 'fourth', 'fifth', 'sixth'][i] || i + 1}, weakest first`
            : strength,
          'mono',
        ),
        el('td', `${count(n)} of ${count(r.planted[i])}`),
        el('td', limit ? watts(limit.power_w) : 'not worked out for this star'),
      );
      body.append(tr);
    });
    table.append(thead, body);
    const scroll = el('div', undefined, 'scroll');
    scroll.append(table);
    box.append(scroll);
    let note =
      "A strength is a line's height over one scan, in units of the noise there, for a line that stays in one channel. " +
      'A quarter of the lines are planted drifting faster than the steady search covers today, on purpose, so the record shows where the search stops.';
    if (at)
      note +=
        ` The power takes the star at ${at.distance_pc} parsecs and the telescope's sensitivity as ${limits.sefd_jy} Jy. ` +
        `That ${limits.sefd_jy} Jy is nominal: no recording here was held to a source of known flux. ` +
        'A real line loses power between channels, so a real transmitter needs more than the table says.';
    box.append(el('p', note, 'fine'));
    // A product holds at most a megabyte, and a slice too full for it leaves narrow lines with nothing to judge by.
    if (r.crowded)
      box.append(
        el(
          'p',
          `${plural(r.crowded, 'narrow line', 'narrow lines')} in these slices are counted as crowded: a slice too full for its product, which holds at most a megabyte, kept nothing to say of which kind each is. None of them can be an event.`,
          'fine',
        ),
      );
    if (r.unjudged)
      box.append(
        el(
          'p',
          `${plural(r.unjudged, 'narrow line', 'narrow lines')} in these slices are counted as unjudged: each could have been an event, and its slice's product kept nothing to judge it by. A slice with any may hold more events than the record lists.`,
          'fine',
        ),
      );
    if (!opts.tall) return box;
    // The fast search, in one line: a fast event is a narrow line drifting faster than the three searches reach.
    if (star.fast) {
      const f = star.fast;
      const back = f.found.reduce((a, n) => a + n, 0);
      const of = f.of.reduce((a, n) => a + n, 0);
      const at = f.events.map((e) => `${e.f.toFixed(3)} MHz at ${e.drift} Hz/s`).slice(0, 5);
      box.append(
        el(
          'p',
          'A fast event is a narrow line drifting faster than the three searches reach, from about 0.57 to 4.6 hertz a second, ' +
            `seen again in each scan on the star and in none off it. In ${plural(f.slices, 'slice', 'slices')} read so far the fast search found ` +
            (f.events.length
              ? `${plural(f.events.length, 'fast event', 'fast events')}, ${at.join(', ')}${f.events.length > at.length ? ' and more' : ''}`
              : 'no fast event') +
            `, and ${count(back)} of the ${count(of)} lines planted at 1.5 hertz a second came back. ` +
            'The search adds up a track, so a short burst in each scan can pass for a line. A closer look tells the two apart.',
          'fine',
        ),
      );
    }
    const details = el('details');
    details.append(
      el('summary', `What each slice kept at the tracker, for the ${plural(r.slices, 'slice', 'slices')} read so far`),
    );
    details.append(
      el(
        'p',
        'Beside its answer a reading keeps a product, what stood above the noise in the slice, and a source, which bytes of the archive the slice was. ' +
          'With the two, anyone can judge the slice again without the archive and check any part of it against the archive. Each name below is the hash of the bytes it links to.',
        'fine',
      ),
    );
    const rows = el('table', undefined, 'plain');
    const rhead = el('tr');
    rhead.append(
      el('th', 'Slice'),
      el('th', 'Planted lines found'),
      el('th', 'Faintest found'),
      el('th', 'Where the product was full'),
      el('th', 'Product'),
      el('th', 'Source'),
    );
    const rth = el('thead');
    rth.append(rhead);
    const rbody = el('tbody');
    const blob = (name) => {
      const td = el('td', undefined, 'mono');
      if (!name) {
        td.textContent = 'not named';
        return td;
      }
      const a = el('a', shortName(name));
      a.href = `${s.tracker}b/${name}`;
      a.title = name;
      td.append(a);
      return td;
    };
    star.planted.forEach((k, i) => {
      if (!k) return;
      const [found, planted, crowded, unjudged, product, source, number] = k;
      const faintest = strengthAt(found.findIndex((n) => n > 0));
      const left = [];
      if (crowded) left.push(`${count(crowded)} crowded`);
      if (unjudged) left.push(`${count(unjudged)} unjudged`);
      const tr = el('tr');
      tr.append(
        el('td', number),
        el('td', `${count(found.reduce((a, n) => a + n, 0))} of ${count(planted)}`),
        el('td', faintest === null ? 'none' : `strength ${faintest}`),
        el('td', left.join(', ') || 'none'),
        blob(product),
        blob(source),
      );
      rbody.append(tr);
    });
    rows.append(rth, rbody);
    const rscroll = el('div', undefined, 'scroll');
    rscroll.append(rows);
    details.append(rscroll);
    box.append(details);
    return box;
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
      drawStar(
        host,
        s,
        opts,
        star,
        `${star.target.replace(/^HIP/, 'HIP ')}, as the Green Bank Telescope recorded it on ${star.date}`,
      );
      // The readings kept on an earlier version of the star's problem, which a newer version replaced. On the home
      // page they are said in a sentence; on the board each earlier version is drawn as the newest is.
      for (const was of star.earlier || []) {
        if (!was.counts.readings && !was.counts.sealed) continue;
        const words = `${star.target.replace(/^HIP/, 'HIP ')}, version ${was.version} of its problem, which version ${star.versions} replaced: the readings kept on it`;
        if (opts.tall) drawStar(host, s, opts, was, words);
        else {
          const sec = el('section', undefined, 'star');
          sec.append(el('h2', words), countsOf(was));
          host.append(sec);
        }
      }
    }
  }

  /* One version of a star's problem: its heading, its sentence, its band and what the colours mean. */
  function drawStar(host, s, opts, star, heading) {
    const sec = el('section', undefined, 'star');
    sec.append(el('h2', heading), countsOf(star));
    const band = el('div');
    const mine = opts.key ? star.by.findIndex((k) => k.toLowerCase() === opts.key) : -1;
    sec.append(band, legend(star, mine));
    if (star.reading && star.planted) sec.append(plantedOf(star, s, opts));
    host.append(sec);
    drawBand(band, star, {
      tall: opts.tall,
      mine,
      resting:
        'A bar is a slice, about 3 MHz of the band. Its height is how many narrow lines the search found there. The names under the band are the transmitters of ours that send there, phones, radar and satellites, and the one stretch kept quiet.',
    });
  }

  /* A star's newest version and each earlier one it has. */
  const versionsOf = (star) => [star, ...(star.earlier || [])];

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
    const earlier = t.earlier && t.earlier.readings ? t.earlier.readings : 0;
    const slices = s.stars.flatMap(versionsOf).reduce((a, v) => a + v.counts.read_twice + v.counts.read_once, 0);
    const held = `It holds ${plural(t.readings, 'reading', 'readings')} now, of ${plural(slices, 'slice', 'slices')}`;
    if (!t.readings) p.textContent = 'It holds no reading yet.';
    else if (mine === t.readings)
      p.textContent = `${held}, all from the maintainers' own keys. No volunteer's machine has a reading on it yet.`;
    else if (!mine)
      p.textContent = `${held}, from ${plural(others, 'key', 'keys')}, none of them the maintainers' own.`;
    else
      p.textContent = `${held}: ${count(mine)} from the maintainers' own keys and ${count(t.readings - mine)} from ${plural(others, 'other key', 'other keys')}.`;
    // A slice read on two versions of its star's problem is counted on each, and the sentence says how many are old.
    if (earlier)
      p.textContent += ` ${plural(earlier, 'reading is', 'readings are')} on an earlier version of a star's problem.`;
  }

  /* What the home page says where nothing is open. The script writes both and the page holds neither, since an AI agent
     reads the page's text without running this, and would tell its person that the project is closed. */
  const NO_STAR =
    'Not open now. No star is published for reading on the public record. When one is, the line to hand your agent is shown here.';
  const NO_SEARCHES =
    'The problem of better searches is not on the record now. The checks in the repository run on any machine meanwhile.';

  function notice(id, words) {
    const p = document.getElementById(id);
    if (!p) return;
    p.textContent = words;
    p.hidden = !words;
  }

  /* The home page: the stars, and the line to hand an agent only while there is a star to read. */
  function drawHome(s) {
    const open = s.stars.length > 0;
    document.getElementById('say').hidden = !open;
    notice('closed', open ? '' : NO_STAR);
    starsHost.hidden = !open;
    if (open) drawStars(starsHost, s, { tall: false });
    drawWhose(s);
    notice('searches-closed', s.searches ? '' : NO_SEARCHES);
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
    const earlier = t.earlier && t.earlier.readings ? t.earlier.readings : 0;
    // What is read on the newest versions comes first, and what an earlier version keeps after it, in its own words.
    const now = t.readings - earlier;
    const kept = `${plural(earlier, 'reading', 'readings')} of an earlier version of a star's problem ${earlier === 1 ? 'is' : 'are'} kept below.`;
    totals.textContent = now
      ? `${plural(now, 'reading', 'readings')} of ${plural(t.stars, 'star', 'stars')}: ${count(t.read_twice)} of ${plural(t.slices, 'slice', 'slices')} read twice${t.read_twice ? `, ${count(t.blind)} of those pairs blind` : ''}, and ${plural(t.events - (t.earlier ? t.earlier.events : 0), 'event', 'events')}.${earlier ? ` ${kept}` : ''}`
      : t.slices
        ? `${plural(t.slices, 'slice', 'slices')} of ${plural(t.stars, 'star', 'stars')} wait for a first reading.${earlier ? ` ${kept}` : ''}`
        : 'No reading is on the record yet.';
    // Where nothing is read, the way to be the first stands here, and it is the line the front page gives.
    let first = document.getElementById('first');
    if (!now && t.slices && !first) {
      first = el('p', undefined, 'first');
      first.id = 'first';
      const a = el('a', 'Hand your AI agent the line on the front page');
      a.href = '/#say';
      first.append(a, document.createTextNode(' and your machine reads the first.'));
      totals.after(first);
    } else if (first) first.hidden = Boolean(now);
    const events = document.getElementById('events');
    events.replaceChildren();
    const all = s.stars.flatMap((star) =>
      versionsOf(star).flatMap((v) => v.events.map((e) => ({ star, e, version: v === star ? 0 : v.version }))),
    );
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
    for (const { star, e, version } of all) {
      const tr = el('tr');
      const looks = !e.looks
        ? 'not asked yet'
        : (e.looks.verdicts.length ? e.looks.verdicts.join(', ') : 'none opened yet') +
          (e.looks.sealed ? `, ${e.looks.sealed} sealed` : '');
      tr.append(
        el('td', `${star.target.replace(/^HIP/, 'HIP ')}, slice ${e.slice}${version ? `, version ${version}` : ''}`),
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
      if (!limitsAsked && last.stars.flatMap(versionsOf).some((star) => star.reading)) {
        limitsAsked = true;
        try {
          const r = await fetch('/data/limits.json');
          if (r.ok) limits = await r.json();
        } catch (e) {
          limits = null;
        }
      }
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
      for (const band of starsHost.querySelectorAll('.star > div:not(.planted)')) band._states = undefined;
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
