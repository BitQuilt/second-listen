// Second Listen's world, on this machine alone: a tracker, one problem of slices of a real cadence from Breakthrough
// Listen's archive, each a record:2 piece, and a small site that serves the join page, a releases page with the quilt
// executable, the cause's repository over git's plain HTTP, and the board. Every request is written to a log.
//
//   npx tsx listen-world.mts <repo root> <base port> <quilt executable> <out folder> <git folder> <cause repo name>
import { appendFileSync, createReadStream, existsSync, mkdirSync, mkdtempSync, readFileSync, statSync, writeFileSync } from 'node:fs';
import { createServer } from 'node:http';
import { tmpdir } from 'node:os';
import { join, normalize } from 'node:path';

const [root, baseArg, binary, out, gitFolder, repoName] = process.argv.slice(2) as [string, string, string, string, string, string];
const { Store } = await import(`${root}/packages/tracker/src/index.ts`);
const { hostedDoor } = await import(`${root}/packages/hosted/src/mount.ts`);
const { quiltOver } = await import(`${root}/packages/hosted/test/helpers.ts`);

const TRACKER_PORT = Number(baseArg);
const SITE_PORT = TRACKER_PORT + 2;
const base = `http://127.0.0.1:${TRACKER_PORT}/`;
const site = `http://127.0.0.1:${SITE_PORT}/`;
const repo = join(gitFolder, repoName);
const REPO_URL = `${site}git/${repoName}/.git`;
mkdirSync(out, { recursive: true });
const log = join(out, 'requests.jsonl');
const now = () => new Date().toISOString();
const logged =
  (where: string, serve: (req: any, res: any) => void) =>
  (req: any, res: any): void => {
    const started = Date.now();
    res.on('finish', () => {
      if (String(req.url).startsWith('/git/') && res.statusCode === 200) return;
      const line = { t: now(), where, m: req.method, p: req.url, s: res.statusCode, ms: Date.now() - started };
      appendFileSync(log, `${JSON.stringify({ ...line, ua: String(req.headers['user-agent'] ?? '').slice(0, 40) })}\n`);
    });
    serve(req, res);
  };

const { tracker } = hostedDoor({
  store: new Store(':memory:'),
  tracker: { url: base, ipSalt: 'listen', name: 'A tracker on this machine, for a test' },
  hosted: { trackerUrl: () => base, keySecret: 'listen-secret', home: mkdtempSync(join(tmpdir(), 'listen-hosted-')) },
});
const trackerServer = createServer(logged('tracker', (req, res) => void tracker.handle(req, res)));
await new Promise<void>((done) => trackerServer.listen(TRACKER_PORT, '127.0.0.1', () => done()));

// The slices: real slices of the cadence hip17147-a, each named by its number in the cadence's manifest.
const manifest = JSON.parse(readFileSync(join(repo, 'MANIFEST.json'), 'utf8'));
const CADENCE = 'hip17147-a';
const cad = manifest.cadences[CADENCE];
const FCH1 = 1926.26953125;
const FOFF = -2.835503418452676e-6;
const FINE = 1048576;
const NUMBERS = [30, 102, 140, 168, 200, 252];
const rows = NUMBERS.map((k) => ({
  cadence: CADENCE,
  number: k,
  target: cad.target,
  date: cad.date,
  top: (FCH1 + FOFF * k * FINE).toFixed(2),
  bottom: (FCH1 + FOFF * ((k + 1) * FINE - 1)).toFixed(2),
}));
const pattern = {
  title: `Second Listen: the cadence ${CADENCE}, searched again slice by slice`,
  done_when:
    'Every slice of this cadence has been searched on two machines of unrelated keys, and both readings of each are kept on the record.',
  slug: 'second-listen-hip17147-a',
  topics: ['seti', 'second-listen', 'breakthrough-listen', 'radio', 'green-bank'],
  settings: { challenge_window_h: 48, lease_h: 2, endgame_at: 1, budget: 6, patch_max: 0 },
  data: { slices: rows },
  pieces: {
    'slice/*': {
      count: rows.length,
      verifier: 'record:2',
      requires: ['shell'],
      data: { s: 'slices' },
      brief:
        "Slice {s.number} of the cadence {s.cadence}: the six scans the Green Bank Telescope took for Breakthrough Listen on {s.date}, three on the star {s.target} and three on other stars, each cut to the same run of fine channels, from {s.top} down to {s.bottom} MHz. In a clone of Second Listen's repository, run python3 slice/run.py {s.cadence} {s.number}, which reads only this slice from the archive, some 300 MB, and searches it, and hand back the one line of JSON it prints, as it was printed. The answer names the slice by the hash of its samples, so two machines that read the same bytes give the same samples. Each slice is read on two machines of unrelated keys, and both readings are kept.",
      schema: {
        type: 'object',
        additionalProperties: false,
        required: ['samples', 'events', 'frequencies_mhz', 'drifts_hz_s', 'hits', 'still', 'off_target', 'not_again'],
        properties: {
          samples: { type: 'string', minLength: 71, maxLength: 71 },
          events: { type: 'integer' },
          frequencies_mhz: { type: 'array', maxItems: 50, items: { type: 'number', tolerance: 0.00001 } },
          drifts_hz_s: { type: 'array', maxItems: 50, items: { type: 'number', tolerance: 0.05 } },
          hits: { type: 'integer' },
          still: { type: 'integer' },
          off_target: { type: 'integer' },
          not_again: { type: 'integer' },
        },
      },
      agree: ['samples', 'events', 'frequencies_mhz', 'drifts_hz_s'],
    },
  },
};
const owner = quiltOver(base, 9, 'anthropic/claude');
const problem = (await owner.publish(pattern)).hash as string;
const state = (await (await fetch(`${base}p/${problem}/state`)).json()) as { pieces: { name: string; hash: string; state: string }[] };
const slices = Object.fromEntries(state.pieces.map((p, i) => [p.name, `${CADENCE} slice ${rows[i]!.number}`]));

// The site.
const join_ = readFileSync(join(repo, 'JOIN.txt'), 'utf8')
  .replaceAll('{RELEASES}', `${site}releases/latest/download`)
  .replaceAll('{TRACKER}', base)
  .replaceAll('{REPO}', REPO_URL)
  .replaceAll('{PROBLEM}', problem)
  .replaceAll('{BOARD}', `${site}board/`);
const releases = `<!doctype html><html><head><title>Release v0.2.11 · BitQuilt/bitquilt</title></head><body><h1>v0.2.11</h1>
<ul><li><a href="${site}releases/latest/download/quilt-darwin-arm64">quilt-darwin-arm64</a></li></ul></body></html>`;
const board = readFileSync(join(repo, 'board', 'index.html'), 'utf8');
const config = JSON.stringify({ tracker: base, problem, slices });
const siteServer = createServer(
  logged('site', (req, res) => {
    const path = (req.url ?? '/').split('?')[0];
    if (path === '/join.txt') return void res.writeHead(200, { 'content-type': 'text/plain; charset=utf-8' }).end(join_);
    if (path === '/board/' || path === '/board/index.html')
      return void res.writeHead(200, { 'content-type': 'text/html; charset=utf-8' }).end(board);
    if (path === '/board/config.json') return void res.writeHead(200, { 'content-type': 'application/json' }).end(config);
    if (path === '/releases/latest' || path === '/releases/latest/')
      return void res.writeHead(200, { 'content-type': 'text/html; charset=utf-8' }).end(releases);
    if (path === '/releases/latest/download/quilt-darwin-arm64') {
      res.writeHead(200, { 'content-type': 'application/octet-stream', 'content-length': statSync(binary).size });
      return void createReadStream(binary).pipe(res);
    }
    if (path.startsWith('/git/')) {
      const file = normalize(join(gitFolder, path.slice('/git/'.length)));
      if (!file.startsWith(gitFolder) || !existsSync(file) || !statSync(file).isFile())
        return void res.writeHead(404, { 'content-type': 'text/plain' }).end('not found\n');
      res.writeHead(200, { 'content-type': 'application/octet-stream', 'content-length': statSync(file).size });
      return void createReadStream(file).pipe(res);
    }
    res.writeHead(404, { 'content-type': 'text/plain' }).end('not found\n');
  }),
);
await new Promise<void>((done) => siteServer.listen(SITE_PORT, '127.0.0.1', () => done()));

const world = { tracker: base, site, join: `${site}join.txt`, board: `${site}board/`, repo: REPO_URL, problem, pieces: state.pieces, slices };
writeFileSync(join(out, 'world.json'), `${JSON.stringify(world, null, 2)}\n`);
console.log(JSON.stringify(world));
setInterval(() => {}, 60_000);
