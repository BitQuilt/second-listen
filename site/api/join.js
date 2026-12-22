/**
 * The join page an agent reads, as plain text: the repository's JOIN.txt with the addresses filled in and with what
 * is open now, read from the tracker a moment ago.
 *
 * `tools/site.py` copies JOIN.txt beside this as `join.template.txt` and writes `data/step.json`. The words in braces
 * there are filled here: the site, the tracker, where the executable and the archive are and what each hashes to, the
 * commit the archive was built from, the step the record takes answers from, the reduction, the judge, the fast
 * reduction and the fast judge a problem of the new reading takes them from, as the build named them in
 * `data/step.json`, each star open for reading with how many slices still want a reading, the problem a new machine
 * reads first, and the problems of closer looks and of better searches where there are any. Where the tracker does not
 * answer, the page says so and still gives the way in.
 *
 * The site's address is the one the request came to, so the page is right under any name the site is served at.
 */
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { settings, summarize } from './summary.js';

const HELD_S = 60;

/** The lines that say what is open: the stars, the closer looks, the searches, and the problem a newcomer reads. */
export function openNow(s, prefix) {
  if (!s) {
    const none =
      'The tracker did not answer just now, so what is open is not listed here. `quilt search second-listen` lists it.';
    return { stars: none, problem: '<a problem of slices>', looks: none, searches: none };
  }
  const left = (star) => star.counts.slices - star.counts.read_twice;
  const open = s.stars.filter((star) => left(star) > 0);
  const stars = s.stars.length
    ? [
        'The stars being read, each a problem of slices:',
        '',
        ...s.stars.map(
          (star) =>
            `    ${star.slug}    ${star.target}, recorded ${star.date}: ${star.counts.slices} slices, ` +
            (left(star) ? `${left(star)} still want a reading` : 'every one read twice'),
        ),
      ].join('\n')
    : 'No star is published for reading yet.';
  const asked = s.stars.flatMap((star) => star.events.filter((e) => e.looks).map(() => star.slug));
  const looks = asked.length
    ? `The problems of closer looks: ${[...new Set(asked)].map((slug) => `\`${slug}-looks\``).join(', ')}.`
    : 'No event waits for a closer look now. The problem of closer looks for a star is its slug with `-looks` after it, once its slices have turned up an event.';
  const searches = s.searches
    ? `The problem of better searches is \`${prefix}-searches\`.`
    : 'The problem of better searches is not published on this tracker yet. The checks in the repository run on any machine meanwhile.';
  return { stars, problem: (open[0] || s.stars[0] || { slug: '<a problem of slices>' }).slug, looks, searches };
}

/** JOIN.txt with every word in braces filled. */
export function filled(template, cfg, site, step, open, names = {}) {
  const unsaid = 'not said by this build of the site';
  const words = {
    REDUCE: names.reduce || unsaid,
    JUDGE: names.judge || unsaid,
    FAST_REDUCE: names.fast_reduce || unsaid,
    FAST_JUDGE: names.fast_judge || unsaid,
    SITE: site,
    TRACKER: cfg.tracker,
    RELEASES: cfg.releases,
    QUILT: Object.entries(cfg.quilt)
      .map(([name, hash]) => `       ${hash.replace('sha256:', '')}  ${name}`)
      .join('\n'),
    ARCHIVE: `${site}/second-listen.tar.gz`,
    ARCHIVE_HASH: names.archive ? names.archive.sha256.replace('sha256:', '') : unsaid,
    COMMIT: names.commit || unsaid,
    REPO: cfg.repository,
    STEP: step,
    STARS: open.stars,
    PROBLEM: open.problem,
    LOOKS: open.looks,
    SEARCHES: open.searches,
  };
  return template.replace(/\{([A-Z_]+)\}/g, (all, name) => (name in words ? words[name] : all));
}

export default async function handler(req, res) {
  const cfg = settings();
  const host = String(req.headers['x-forwarded-host'] || req.headers.host || '');
  const local = /^(localhost|127\.0\.0\.1)(:\d+)?$/.test(host);
  const site = host ? `${local ? 'http' : 'https'}://${host}` : cfg.site;
  const template = readFileSync(join(process.cwd(), 'join.template.txt'), 'utf8');
  const built = JSON.parse(readFileSync(join(process.cwd(), 'data', 'step.json'), 'utf8'));
  const step = built.step;
  let s = null;
  try {
    const get = async (path) => {
      const r = await fetch(cfg.tracker + path, { headers: { 'user-agent': 'second-listen-site' } });
      if (!r.ok) throw new Error(`${path} answered ${r.status}`);
      return r.json();
    };
    s = await summarize(cfg, get);
  } catch {
    s = null;
  }
  res.statusCode = 200;
  res.setHeader('content-type', 'text/plain; charset=utf-8');
  res.setHeader('cache-control', s ? `public, max-age=0, s-maxage=${HELD_S}, stale-while-revalidate=600` : 'no-store');
  res.end(filled(template, cfg, site, step, openNow(s, cfg.prefix), built));
}
