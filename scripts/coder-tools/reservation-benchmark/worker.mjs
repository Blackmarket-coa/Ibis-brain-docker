// Trusted protocol adapter only. Host-side assertions/hidden cases are not mounted.
import { createInterface } from 'node:readline';
import { readFileSync } from 'node:fs';
import { createContext, SourceTextModule } from 'node:vm';
const root = process.argv[2];
// VM linking restricts imports. Docker remains the security boundary: node:vm
// is not a security sandbox, including when host callbacks cross this boundary.
const context = createContext({}, { codeGeneration: { strings: false, wasm: false } });
const modules = new Map(['keys.mjs', 'inventory.mjs', 'reservations.mjs'].map(name =>
  [name, new SourceTextModule(readFileSync(root + '/' + name, 'utf8'), { context, identifier: name })]));
const link = name => {
  if (!name.startsWith('./') || !modules.has(name.slice(2))) throw new Error('unapproved import');
  return modules.get(name.slice(2));
};
for (const module of modules.values()) {
  if (module.status === 'unlinked') await module.link(link);
}
for (const module of modules.values()) await module.evaluate({ timeout: 1000 });
const { Inventory } = modules.get('inventory.mjs').namespace;
const { Reservations } = modules.get('reservations.mjs').namespace;
const { requestKey } = modules.get('keys.mjs').namespace;
let inventory, service, calls = 0, release, jobs = new Map();
function reset(stock, mode) {
  calls = 0; jobs = new Map();
  const barrier = new Promise(resolve => { release = resolve; });
  inventory = new Inventory(stock, async () => {
    calls++;
    const ordinal = calls;
    if (mode === 'barrier' || mode === 'barrier_fail_first') await barrier;
    if ((mode === 'fail_once' || mode === 'barrier_fail_first') && ordinal === 1) throw new Error('synthetic storage failure');
  });
  service = new Reservations(inventory);
}
async function dispatch(packet) {
  switch (packet.op) {
    case 'reset': reset(packet.stock, packet.mode); return true;
    case 'key': return requestKey(packet.owner, packet.requestId);
    case 'start': {
      if (jobs.has(packet.job)) throw new Error('duplicate job');
      const promise = packet.kind === 'inventory'
        ? inventory.take(packet.args.sku, packet.args.quantity) : service.reserve(packet.args);
      jobs.set(packet.job, Promise.resolve(promise).then(value => ({ ok: true, value, frozen: Object.isFrozen(value) }),
        error => ({ ok: false, error: String(error?.message ?? error).slice(0,200) })));
      return true;
    }
    case 'release': release(); return true;
    case 'wait': return await Promise.all(packet.jobs.map(job => jobs.get(job)));
    case 'stock': return inventory.stock(packet.sku);
    case 'calls': return calls;
    case 'same': {
      const values = await Promise.all(packet.jobs.map(job => jobs.get(job)));
      return values.every(result => result.ok && result.value === values[0].value);
    }
    default: throw new Error('unsupported operation');
  }
}
console.log('BMC_BENCH ' + JSON.stringify({ ready: true }));
const input = createInterface({ input: process.stdin, crlfDelay: Infinity });
input.on('line', async line => {
  let packet;
  try {
    if (line.length > 20000) throw new Error('oversized command');
    packet = JSON.parse(line);
    const value = await dispatch(packet);
    console.log('BMC_BENCH ' + JSON.stringify({ id: packet.id, ok: true, value }));
  } catch (error) {
    console.log('BMC_BENCH ' + JSON.stringify({ id: packet?.id, ok: false, error: String(error.message).slice(0,200) }));
  }
});
