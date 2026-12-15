/**
 * The site on this machine: the files of `site/` as they are, and `/api/summary` answered by the same function the
 * site's host runs.
 *
 *     SL_TRACKER=http://127.0.0.1:4996/ SL_OWNER=0x... node harness/site-dev.mjs [port]
 *
 * SL_TRACKER and SL_OWNER name a tracker and the key whose problems are Second Listen's there, for trying the pages
 * against a private tracker; without them the pages read the tracker `site/config.json` names. It listens on this
 * machine alone.
 */
import { createReadStream, existsSync, statSync } from 'node:fs';
import { createServer } from 'node:http';
import { extname, join, normalize } from 'node:path';
import { fileURLToPath } from 'node:url';

const SITE = fileURLToPath(new URL('../site/', import.meta.url));
process.chdir(SITE);
const { default: summary } = await import(new URL('../site/api/summary.js', import.meta.url).href);
const { default: joinPage } = await import(new URL('../site/api/join.js', import.meta.url).href);
const TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.txt': 'text/plain; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.gz': 'application/gzip',
};
const port = Number(process.argv[2] || 4997);

createServer((req, res) => {
  const path = decodeURIComponent(new URL(req.url, 'http://x').pathname);
  if (path === '/api/summary') return void summary(req, res);
  // The site's host sends these two paths to the join route (site/vercel.json).
  if (path === '/join.txt' || path === '/llms.txt') return void joinPage(req, res);
  // The page the link's card is drawn from, which is no part of the site.
  if (path === '/og') {
    res.writeHead(200, { 'content-type': TYPES['.html'], 'cache-control': 'no-store' });
    return void createReadStream(fileURLToPath(new URL('./og.html', import.meta.url))).pipe(res);
  }
  // A path names a file under site/ and nothing above it; a folder or a bare name is its page.
  const clean = normalize(path).replace(/^([/\\]|\.\.[/\\]?)+/, '');
  let file = join(SITE, clean);
  if (!file.startsWith(SITE)) return void res.writeHead(403).end();
  if (existsSync(file) && statSync(file).isDirectory()) file = join(file, 'index.html');
  if (!existsSync(file) && existsSync(`${file}.html`)) file = `${file}.html`;
  if (!existsSync(file) || clean.startsWith('api'))
    return void res.writeHead(404, { 'content-type': 'text/plain' }).end('No such page.');
  res.writeHead(200, {
    'content-type': TYPES[extname(file)] || 'application/octet-stream',
    'cache-control': 'no-store',
  });
  createReadStream(file).pipe(res);
}).listen(port, '127.0.0.1', () => console.log(`the site is at http://127.0.0.1:${port}/`));
