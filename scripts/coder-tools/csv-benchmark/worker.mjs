// Trusted protocol adapter. Host oracle/cases are not mounted; Docker is the security boundary.
import { createInterface } from 'node:readline';
import { readFileSync } from 'node:fs';
import { createContext, SourceTextModule } from 'node:vm';
const root = process.argv[2];
const context = createContext({}, { codeGeneration: { strings: false, wasm: false } });
const modules = new Map(['keys.mjs', 'inventory.mjs', 'reservations.mjs'].map(name =>
  [name, new SourceTextModule(readFileSync(root + '/' + name, 'utf8'), { context, identifier: name })]));
for (const module of modules.values()) {
 if (module.status === 'unlinked') await module.link(name => {
  if (!name.startsWith('./') || !modules.has(name.slice(2))) throw new Error('unapproved import');
  return modules.get(name.slice(2));
 });
}
for (const module of modules.values()) await module.evaluate({ timeout: 1000 });
const parse = modules.get('keys.mjs').namespace.parseRecord;
const caller = modules.get('reservations.mjs').namespace.parseVendorRow;
function invoke(packet) {
 const fn = packet.caller ? caller : parse;
 return Object.hasOwn(packet, 'delimiter') ? fn(packet.text, packet.delimiter) : fn(packet.text);
}
function safe(result) { return Array.isArray(result) && result.length <= 20001 && result.every(v => typeof v === 'string'); }
function dispatch(packet) {
 if (packet.op === 'parse' || packet.op === 'fresh') {
  try {
   const first = invoke(packet);
   if (!safe(first)) return { threw: false, valid: false };
   if (packet.op === 'parse') return { threw: false, valid: true, fields: Array.from(first) };
   try { first.push('synthetic prior-output mutation'); } catch {}
   try { if (first.length > 0) first[0] = 'synthetic prior-output mutation'; } catch {}
   const second = invoke(packet);
   return { threw: false, valid: safe(second), fresh: second !== first, fields: safe(second) ? Array.from(second) : null };
  } catch { return { threw: true }; }
 }
 throw new Error('unsupported operation');
}
console.log('BMC_BENCH ' + JSON.stringify({ ready: true }));
createInterface({ input: process.stdin, crlfDelay: Infinity }).on('line', line => {
 let packet;
 try {
  if (line.length > 20000) throw new Error('oversized command');
  packet = JSON.parse(line);
  console.log('BMC_BENCH ' + JSON.stringify({ id: packet.id, ok: true, value: dispatch(packet) }));
 } catch { console.log('BMC_BENCH ' + JSON.stringify({ id: packet?.id, ok: false, error: 'protocol operation failed' })); }
});
