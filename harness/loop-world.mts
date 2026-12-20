// A tracker on this machine alone, for a rehearsal of the loop: nothing but BitQuilt's reference tracker over a
// store that is gone when it stops. It publishes nothing: the rehearsal's owner does, with the quilt executable.
// harness/rehearse.sh starts it and harness/README.md says how the whole rehearsal runs.
//
//   node <bitquilt>/node_modules/tsx/dist/cli.mjs harness/loop-world.mts <bitquilt checkout> <port>
import { createServer } from 'node:http';

const [root, portArg] = process.argv.slice(2) as [string, string];
const { Store, createTracker } = await import(`${root}/packages/tracker/src/index.ts`);
const port = Number(portArg);
const base = `http://127.0.0.1:${port}/`;
const tracker = createTracker({
  store: new Store(':memory:'),
  url: base,
  ipSalt: 'rehearsal',
  name: 'A tracker on this machine, for a rehearsal',
});
const server = createServer((req, res) => void tracker.handle(req, res));
await new Promise<void>((done) => server.listen(port, '127.0.0.1', () => done()));
console.log(JSON.stringify({ tracker: base }));
setInterval(() => {}, 60_000);
