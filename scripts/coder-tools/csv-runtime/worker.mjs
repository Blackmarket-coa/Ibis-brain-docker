// CODER-60: bounded synchronous invocation. Docker, not VM, is the security boundary.
import { createInterface } from 'node:readline';
import { readFileSync } from 'node:fs';
import { createContext, SourceTextModule, Script } from 'node:vm';
const context = createContext({}, { codeGeneration: { strings: false, wasm: false } });
const modules = new Map(['keys.mjs', 'inventory.mjs', 'reservations.mjs'].map(name =>
  [name, new SourceTextModule(readFileSync(process.argv[2] + '/' + name, 'utf8'), { context, identifier: name })]));
for (const module of modules.values()) {
  if (module.status === 'unlinked') await module.link(name => {
    if (!name.startsWith('./') || !modules.has(name.slice(2))) throw new Error('unapproved import');
    return modules.get(name.slice(2));
  });
}
for (const module of modules.values()) await module.evaluate({ timeout: 1000 });
const parse = modules.get('keys.mjs').namespace.parseRecord;
const caller = modules.get('reservations.mjs').namespace.parseVendorRow;
if (typeof parse !== 'function' || typeof caller !== 'function') throw new Error('missing parser export');
Object.defineProperty(context, '__bmcFunctions', { value: [parse, caller], configurable: true });
// Invocation, output validation, fresh-array mutation and serialization all share the deadline.
const dispatch = new Script(`((functions) => {
  function invoke(packet) {
    const fn = functions[packet.caller ? 1 : 0];
    return Object.hasOwn(packet, 'delimiter') ? fn(packet.text, packet.delimiter) : fn(packet.text);
  }
  function safe(value) {
    return Array.isArray(value) && value.length <= 20001 && value.every(v => typeof v === 'string');
  }
  return packet => {
    let result;
    try {
      const first = invoke(packet);
      if (!safe(first)) result = { threw: false, valid: false };
      else if (packet.op === 'parse') result = { threw: false, valid: true, fields: Array.from(first) };
      else {
        try { first.push('synthetic prior-output mutation'); } catch {}
        try { if (first.length > 0) first[0] = 'synthetic prior-output mutation'; } catch {}
        const second = invoke(packet);
        result = { threw: false, valid: safe(second), fresh: second !== first,
                   fields: safe(second) ? Array.from(second) : null };
      }
    } catch { result = { threw: true }; }
    return JSON.stringify(result);
  };
})(__bmcFunctions)`).runInContext(context, { timeout: 1000 });
delete context.__bmcFunctions;
Object.defineProperty(context, '__bmcDispatch', { value: dispatch });
console.log('BMC_BENCH ' + JSON.stringify({ ready: true }));
const lines = createInterface({ input: process.stdin, crlfDelay: Infinity });
lines.on('line', line => {
  let packet;
  try {
    if (line.length > 20000) throw new Error('oversized command');
    packet = JSON.parse(line);
    if (!['parse', 'fresh'].includes(packet.op)) throw new Error('unsupported operation');
    const encoded = new Script('__bmcDispatch(' + JSON.stringify(packet) + ')')
      .runInContext(context, { timeout: 250 });
    if (typeof encoded !== 'string' || encoded.length > 150000) throw new Error('invalid result frame');
    console.log('BMC_BENCH ' + JSON.stringify({ id: packet.id, ok: true, value: JSON.parse(encoded) }));
  } catch (error) {
    const timedOut = error?.code === 'ERR_SCRIPT_EXECUTION_TIMEOUT';
    console.log('BMC_BENCH ' + JSON.stringify({ id: packet?.id, ok: false,
      error: timedOut ? 'candidate_call_timeout' : 'protocol_operation_failed' }));
    // A timed-out context is never reused for another case or interpreted as a parser throw.
    if (timedOut) { lines.close(); process.stdin.destroy(); process.exitCode = 124; }
  }
});
