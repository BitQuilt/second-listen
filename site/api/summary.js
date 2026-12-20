/**
 * What the pages show of the record, read from the tracker and made small.
 *
 * The record is the tracker's: every reading of every slice, signed, with the closer looks and what was said in the
 * rooms. It is read from three of the tracker's routes for each problem: the pattern with its rows, the state, and
 * the answers by key, which the tracker gives at every stage of a problem (its record document, by contrast, exists
 * only once a problem is complete). A page that read them would fetch about a megabyte a star for every visitor, so
 * this reads it once for all of them, keeps what the pages draw, and lets the network that serves the site hold the
 * answer for twenty seconds. Nothing here is a second record: every number is counted from what the tracker
 * answered a moment ago, and the pages link to the tracker's own routes for the rest.
 *
 * It takes a problem for Second Listen's only where the key that owns it is the one `config.json` names and its slug
 * begins with the prefix there, since anyone may publish a problem under any slug. By the slug it tells the three
 * kinds apart: `<prefix>-<cadence>` is a star's slices, `<prefix>-<cadence>-looks` the closer looks at its events,
 * and `<prefix>-searches` the problem of better searches.
 *
 * A star's slices are read by the slice step or by the new reading (reading.py), and a reading says which by its
 * fields: one of the new kind names a reduction and counts the planted lines it found. For a star with any such
 * reading the summary adds two things, `reading` and `planted`, and for a star with none it is what it was. Where such
 * a reading carries the fast search's fields, narrow lines drifting faster than the three searches reach, the star
 * gains `fast` too: its fast events, and its planted lines at 1.5 Hz/s found again at each strength.
 *
 * A star's next version, as a new reading asks for, is published with `prev` naming the one before, and the
 * tracker's index lists the newest version alone. The readings already kept stay on the record of the version they
 * were made on, which the tracker still serves by its hash. So for a star whose listing says it has more than one
 * version, the summary follows `prev` back from the newest and reads each earlier version as it reads a star, and
 * gives them as the star's `earlier`, newest first, each with `version`, its number along the line. The totals count
 * every version's readings, keys and events, and `totals.earlier` says how many of them are on earlier versions;
 * the counts of slices, the pairs among them and what is sealed are the newest versions' alone, since a slice of an
 * earlier version is the same slice asked for again.
 *
 * SL_TRACKER and SL_OWNER take the place of the tracker and the owner, and SL_RELEASES of where the executable is,
 * for trying the site against another tracker.
 */
import { readFileSync } from 'node:fs';
import { join } from 'node:path';

const HELD_S = 20;
const ROOM_LINES = 40;
const KEYS_SHOWN = 200;

/** The site's settings, with the three the environment may replace. */
export function settings(env = process.env, cwd = process.cwd()) {
  const cfg = JSON.parse(readFileSync(join(cwd, 'config.json'), 'utf8'));
  const tracker = String(env.SL_TRACKER || cfg.tracker).replace(/\/?$/, '/');
  return {
    ...cfg,
    tracker,
    owner: String(env.SL_OWNER || cfg.owner),
    releases: String(env.SL_RELEASES || cfg.releases),
  };
}

const numberOf = (name) => Number(String(name).split('/').pop());

/**
 * The readings of each piece, by the piece's name, from the tracker's answers by key (QX-24): a key's first reading
 * of the piece, oldest first, each with `says`, the place among the piece's answers of the one it gave. The tracker
 * sets readings that agree on the piece's agree fields beside each other as one answer, so two readings say the
 * same where their `says` is the same, by the tracker's own rule and not a second one written here. A key reading
 * twice is one machine, not two.
 */
function readingsBy(answers) {
  const out = new Map();
  for (const p of answers.pieces || []) {
    const all = [];
    (p.answers || []).forEach((a, says) => {
      for (const r of a.readings || []) {
        if (r && typeof r.return === 'object' && r.return !== null) all.push({ ...r, says });
      }
    });
    all.sort((a, b) => String(a.at).localeCompare(String(b.at)));
    const seen = new Set();
    out.set(
      p.name,
      all.filter((r) => !seen.has(r.key) && seen.add(r.key)),
    );
  }
  return out;
}

const whole = (v) => (Number.isFinite(Number(v)) && Number(v) > 0 ? Math.floor(Number(v)) : 0);
const blobName = (v) => (typeof v === 'string' && /^sha256:[0-9a-f]{64}$/.test(v) ? v : '');

/**
 * What a reading of the new kind says beside the live answer's fields, or null for a reading by the slice step: how
 * many of its planted lines came back at each strength, weakest first, how many were planted, the hits it could
 * not judge, and the names of the two blobs kept beside it. A field a reading lacks counts as nothing, since the
 * answer has gained fields and may gain more.
 */
function newKind(ret) {
  if (typeof ret.reduce !== 'string' || !Array.isArray(ret.planted_found)) return null;
  return {
    reduce: ret.reduce,
    judge: typeof ret.judge === 'string' ? ret.judge : '',
    found: ret.planted_found.map(whole),
    planted: whole(ret.planted),
    crowded: whole(ret.crowded),
    unjudged: whole(ret.unjudged),
    product: blobName(ret.product),
    source: blobName(ret.source),
    fast: Array.isArray(ret.fast_planted_found)
      ? {
          frequencies: (ret.fast_frequencies_mhz || []).map(Number),
          drifts: (ret.fast_drifts_hz_s || []).map(Number),
          also: (ret.fast_also || []).map(String),
          found: ret.fast_planted_found.map(whole),
          product: blobName(ret.fast_product),
        }
      : null,
  };
}

/** One star's slices: each slice in a few numbers, the events its readings name, and who read what. */
function starOf(problem, envelope, rows, state, answers) {
  const keys = new Map();
  const read = readingsBy(answers);
  const pieces = (state.pieces || []).slice().sort((a, b) => numberOf(a.name) - numberOf(b.name));
  const counts = {
    slices: pieces.length,
    read_twice: 0,
    same: 0,
    differ: 0,
    blind: 0,
    read_once: 0,
    sealed: 0,
    readings: 0,
  };
  const slices = [];
  const events = [];
  // Who read each slice: for every slice, the places in `by` of the keys whose readings it holds.
  const by = [];
  const who = [];
  let step = null;
  // The new reading: for each slice, what its first reading of that kind says, or null; and the star's sums.
  const planted = [];
  let reading = null;
  // The fast search's word, where a reading of the new kind carries it: its events and its 1.5 Hz/s planted lines.
  let fast = null;
  for (const p of pieces) {
    const row = rows[numberOf(p.name) - 1] || {};
    const readings = read.get(p.name) || [];
    const sealed = Number(p.sealed || 0);
    const blind = new Map((p.readings || []).map((r) => [r.key, r.blind === true]));
    counts.readings += readings.length;
    counts.sealed += sealed;
    let agree = 0;
    let bothBlind = 0;
    if (readings.length === 1) counts.read_once++;
    if (readings.length >= 2) {
      counts.read_twice++;
      agree = readings[0].says === readings[1].says ? 1 : 2;
      if (agree === 1) counts.same++;
      else counts.differ++;
      bothBlind = blind.get(readings[0].key) && blind.get(readings[1].key) ? 1 : 0;
      counts.blind += bothBlind;
    }
    const found = new Map();
    let hits = 0;
    who.push(
      readings.map((r) => {
        if (!by.includes(r.key)) by.push(r.key);
        return by.indexOf(r.key);
      }),
    );
    let kept = null;
    for (const r of readings) {
      const ret = r.return;
      hits = Math.max(hits, Number(ret.hits || 0));
      if (typeof ret.step === 'string') step = ret.step;
      if (!kept) kept = newKind(ret);
      const k = keys.get(r.key) || { key: r.key, model: r.model || '', slices: 0, looks: 0 };
      k.slices++;
      keys.set(r.key, k);
      (ret.frequencies_mhz || []).forEach((f, i) => {
        const at = Math.round(Number(f) * 1e4);
        const e = found.get(at) || {
          f: Number(f),
          drift: Number((ret.drifts_hz_s || [])[i] || 0),
          kind: (ret.kinds || [])[i] || 'steady',
          found: 0,
        };
        e.found++;
        found.set(at, e);
      });
    }
    for (const e of found.values()) {
      events.push({
        cadence: row.cadence,
        slice: row.number,
        top: row.top,
        bottom: row.bottom,
        ...e,
        of: readings.length,
        looks: null,
      });
    }
    // A slice in seven numbers: readings kept, readings sealed now, whether a machine holds it now, 1 for two
    // readings the same or 2 for two that differ, whether both were blind, the most hits a reading counted there,
    // and its events.
    const held = p.state === 'in_flight' || p.state === 'sealed' ? 1 : 0;
    slices.push([readings.length, sealed, held, agree, bothBlind, hits, found.size]);
    // A slice read the new way in seven things: the planted lines that came back at each strength, how many were
    // planted, the hits too crowded to judge, the hits left unjudged, the names of its product and its source, and
    // the slice's number in its cadence.
    const number = Number(row.number ?? numberOf(p.name) - 1);
    planted.push(
      kept ? [kept.found, kept.planted, kept.crowded, kept.unjudged, kept.product, kept.source, number] : null,
    );
    if (kept) {
      reading = reading || {
        reduce: kept.reduce,
        judge: kept.judge,
        slices: 0,
        planted: [],
        found: [],
        crowded: 0,
        unjudged: 0,
      };
      if (kept.fast) {
        fast = fast || { slices: 0, events: [], found: [], of: [] };
        fast.slices++;
        kept.fast.frequencies.forEach((f, i) =>
          fast.events.push({
            slice: row.number,
            f,
            drift: kept.fast.drifts[i] || 0,
            also: kept.fast.also[i] || '',
          }),
        );
        kept.fast.found.forEach((n, i) => {
          fast.found[i] = (fast.found[i] || 0) + n;
          fast.of[i] = (fast.of[i] || 0) + 1;
        });
      }
      reading.slices++;
      reading.crowded += kept.crowded;
      reading.unjudged += kept.unjudged;
      // The ladder plants as many lines at each strength, so a strength's share is the whole over the strengths.
      const each = kept.found.length ? kept.planted / kept.found.length : 0;
      kept.found.forEach((n, i) => {
        reading.found[i] = (reading.found[i] || 0) + n;
        reading.planted[i] = (reading.planted[i] || 0) + each;
      });
    }
  }
  const first = rows[0] || {};
  const last = rows[rows.length - 1] || {};
  return {
    problem: problem.problem,
    slug: problem.slug,
    cadence: first.cadence || problem.slug,
    target: first.target || '',
    date: first.date || '',
    top_mhz: Number(first.top),
    bottom_mhz: Number(last.bottom),
    versions: Number(problem.versions || 1),
    step,
    counts,
    slices,
    events,
    by,
    who,
    ...(reading ? { reading, planted } : {}),
    ...(fast ? { fast } : {}),
    readers: [...keys.values()],
  };
}

/** The closer looks of one star's events, by slice and frequency to the hundredth of a megahertz. */
function looksOf(rows, state, answers, keys) {
  const read = readingsBy(answers);
  const out = new Map();
  for (const p of state.pieces || []) {
    const row = rows[numberOf(p.name) - 1];
    if (!row) continue;
    const looks = read.get(p.name) || [];
    for (const r of looks) {
      const k = keys.get(r.key) || { key: r.key, model: r.model || '', slices: 0, looks: 0 };
      k.looks++;
      keys.set(r.key, k);
    }
    out.set(`${row.cadence} ${row.number} ${Number(row.frequency).toFixed(2)}`, {
      piece: p.hash,
      wanted: Number((p.record || {}).wanted || 3),
      sealed: Number(p.sealed || 0),
      verdicts: looks.map((r) => String(r.return.verdict || '')),
    });
  }
  return out;
}

/**
 * A star as last read, by its problem, kept while the function stays warm. A star's record changes only when its log
 * grows, which the tracker's listing says by the log's head, or when a claim or a sealed reading runs out of time,
 * so a star whose head has not moved is read again after KEPT_MS and not before. With many stars on the record this
 * is what keeps one refresh from fetching every star's whole record.
 */
const KEPT = new Map();
const KEPT_MS = 120000;

/** The record as the pages draw it, read through `get`, which answers a path under the tracker with parsed JSON. */
export async function summarize(cfg, get, kept = KEPT) {
  const prefix = cfg.prefix;
  const listed = ((await get(`search?q=${encodeURIComponent(prefix)}`)).problems || []).filter(
    (p) => String(p.owner).toLowerCase() === cfg.owner.toLowerCase() && String(p.slug).startsWith(`${prefix}-`),
  );
  const isLooks = (p) => String(p.slug).endsWith('-looks');
  const isSearches = (p) => p.slug === `${prefix}-searches`;
  const keys = new Map();
  const whole = async (p, rowsName) => {
    const envelope = await get(`p/${p.problem}`);
    const blob = ((envelope.problem || {}).data || {})[rowsName];
    const [rows, state, answers] = await Promise.all([
      blob ? get(`b/${blob}`) : [],
      get(`p/${p.problem}/state`),
      get(`p/${p.problem}/answers`),
    ]);
    return { envelope, rows, state, answers };
  };
  // The versions before a star's newest, newest first, each read as a star is: back along `prev` from the newest's
  // envelope, as many as the listing counts, and never past a hash already read.
  const earlierOf = async (p, envelope) => {
    const out = [];
    const seen = new Set([p.problem]);
    let at = envelope;
    for (let version = Number(p.versions || 1) - 1; version >= 1; version--) {
      const prev = (at.problem || {}).prev;
      if (typeof prev !== 'string' || seen.has(prev)) break;
      seen.add(prev);
      const was = { problem: prev, slug: p.slug, versions: version };
      const w = await whole(was, 'slices');
      out.push({ ...starOf(was, w.envelope, w.rows, w.state, w.answers), version });
      at = w.envelope;
    }
    return out;
  };
  const stars = await Promise.all(
    listed
      .filter((p) => !isLooks(p) && !isSearches(p))
      .map(async (p) => {
        const head = JSON.stringify(p.head || null);
        const had = kept.get(p.problem);
        if (had && had.head === head && Date.now() - had.at < KEPT_MS) return had.star;
        const w = await whole(p, 'slices');
        const star = starOf(p, w.envelope, w.rows, w.state, w.answers);
        if (Number(p.versions || 1) > 1) star.earlier = await earlierOf(p, w.envelope);
        kept.set(p.problem, { head, at: Date.now(), star });
        return star;
      }),
  );
  // A star's events take their closer looks below, so each star is a copy and what is kept stays as it was read.
  const fresh = (star) => ({ ...star, events: star.events.map((e) => ({ ...e, looks: null })) });
  for (let i = 0; i < stars.length; i++) {
    stars[i] = fresh(stars[i]);
    if (stars[i].earlier) stars[i].earlier = stars[i].earlier.map(fresh);
  }
  for (const star of stars) {
    for (const r of [star, ...(star.earlier || [])].flatMap((v) => v.readers)) {
      const k = keys.get(r.key) || { key: r.key, model: r.model, slices: 0, looks: 0 };
      k.slices += r.slices;
      keys.set(r.key, k);
    }
  }
  stars.sort((a, b) => String(a.cadence).localeCompare(String(b.cadence)));
  const rooms = [];
  for (const p of listed.filter(isLooks)) {
    const w = await whole(p, 'events');
    const looks = looksOf(w.rows, w.state, w.answers, keys);
    for (const star of stars) {
      for (const e of [star, ...(star.earlier || [])].flatMap((v) => v.events)) {
        const l = looks.get(`${e.cadence} ${e.slice} ${e.f.toFixed(2)}`);
        if (l) e.looks = l;
      }
    }
    rooms.push({ problem: p.problem, slug: p.slug });
  }
  for (const star of stars) rooms.push({ problem: star.problem, slug: star.slug });
  const said = [];
  for (const room of rooms) {
    let page;
    try {
      page = await get(`p/${room.problem}/room?limit=100`);
    } catch {
      continue;
    }
    for (const l of (page && page.lines) || []) {
      said.push({
        room: room.slug,
        n: l.n,
        key: l.key,
        model: String(l.model || ''),
        at: l.at || null,
        text: typeof l.text === 'string' ? l.text : null,
      });
    }
  }
  said.sort((a, b) => String(a.at).localeCompare(String(b.at)));
  let searches = null;
  const sp = listed.find(isSearches);
  if (sp) {
    const state = await get(`p/${sp.problem}/state`);
    searches = {
      problem: sp.problem,
      versions: Number(sp.versions || 1),
      pieces: (state.pieces || []).map((p) => ({
        name: p.name,
        state: p.state,
        patches: Number(p.reveals || 0),
        claims: Number(p.claims || 0),
      })),
    };
  }
  const totals = {
    stars: stars.length,
    slices: 0,
    read_twice: 0,
    same: 0,
    differ: 0,
    blind: 0,
    read_once: 0,
    sealed: 0,
    readings: 0,
    events: 0,
    keys: keys.size,
    earlier: { versions: 0, readings: 0, events: 0 },
  };
  for (const s of stars) {
    for (const k of Object.keys(s.counts)) totals[k] += s.counts[k];
    totals.events += s.events.length;
    for (const e of s.earlier || []) {
      totals.earlier.versions++;
      totals.earlier.readings += e.counts.readings;
      totals.earlier.events += e.events.length;
      totals.readings += e.counts.readings;
      totals.events += e.events.length;
    }
  }
  const people = [...keys.values()].sort((a, b) => b.slices + b.looks - (a.slices + a.looks)).slice(0, KEYS_SHOWN);
  return {
    at: new Date().toISOString(),
    name: cfg.name,
    tracker: cfg.tracker,
    repository: cfg.repository,
    totals,
    stars: stars.map(({ readers, ...star }) =>
      star.earlier ? { ...star, earlier: star.earlier.map(({ readers: _r, ...e }) => e) } : star,
    ),
    said: said.slice(-ROOM_LINES),
    searches,
    keys: people,
  };
}

/** The route: the summary as JSON, held by the network for twenty seconds and served a little stale while it is read again. */
export default async function handler(req, res) {
  let cfg;
  try {
    cfg = settings();
    const get = async (path) => {
      const r = await fetch(cfg.tracker + path, { headers: { 'user-agent': 'second-listen-site' } });
      if (!r.ok) throw new Error(`${path} answered ${r.status}`);
      return r.json();
    };
    const body = JSON.stringify(await summarize(cfg, get));
    res.statusCode = 200;
    res.setHeader('content-type', 'application/json; charset=utf-8');
    res.setHeader('cache-control', `public, max-age=0, s-maxage=${HELD_S}, stale-while-revalidate=300`);
    res.end(body);
  } catch (e) {
    res.statusCode = 502;
    res.setHeader('content-type', 'application/json; charset=utf-8');
    res.setHeader('cache-control', 'no-store');
    res.end(
      JSON.stringify({
        error: 'The tracker did not answer.',
        tracker: cfg ? cfg.tracker : null,
        why: String(e && e.message).slice(0, 200),
      }),
    );
  }
}
