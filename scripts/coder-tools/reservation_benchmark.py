"""Synthetic multi-file task; reference and verifier are withheld from model prompts."""
CONTRACT = """Repair this dependency-free inventory reservation package. Preserve exports and public APIs:
requestKey(owner, requestId); Inventory(initial, beforeCommit), stock(sku), async take(sku, quantity);
Reservations(inventory), async reserve({owner, requestId, sku, quantity}).

Owners, request IDs and SKUs must be non-empty primitive strings. Do not coerce or trim them;
punctuation, Unicode and whitespace are meaningful. Quantities must be positive safe integers,
with no coercion. Initial inventory counts are trusted nonnegative safe integers. Unknown SKUs
have zero stock. Invalid operations must reject before calling beforeCommit or changing stock.

Inventory.take atomically claims quantity from stock, or rejects insufficient stock. Concurrent
successful takes must never exceed available stock, and final stock equals initial stock minus
successful quantities. The injected async beforeCommit(sku, quantity) may suspend or throw.
If it throws, restore exactly that operation's quantity without undoing other successes.
Temporary claims may make another simultaneous request reject; a later retry can succeed.
take returns {sku, quantity} on success. No persistence or external side effects are required.

Reservations.reserve is idempotent per exact (owner, requestId) pair. The same pair and same
(sku, quantity) payload must coalesce while pending and reuse the same frozen receipt object
after success, with exactly owner, requestId, sku, quantity. Only one underlying take is allowed
for concurrent identical requests. Another owner is independent. Different tuples must not
collide, including strings containing ':'. A reused pair with a different SKU or quantity must
reject, both while pending and after success, without additional inventory consumption.
After a failed take, the pair is retryable rather than permanently cached as success/failure.
All validation applies to new calls and retries, before mutation or hook calls.

Change only keys.mjs, inventory.mjs and reservations.mjs. Use only relative imports between
these files and built-in JavaScript primitives; no process/global access, dynamic loading,
eval, I/O, test access, dependencies or protocol changes. Return JSON only:
{"files":{"keys.mjs":"complete file text","inventory.mjs":"complete file text",
"reservations.mjs":"complete file text"}}. All three files are required. Do not include tests.
"""

BASELINE = {
"keys.mjs": """export function requestKey(owner, requestId) {
  return owner + ':' + requestId;
}
""",
"inventory.mjs": """export class Inventory {
  constructor(initial, beforeCommit = async () => {}) {
    this.levels = new Map(Object.entries(initial));
    this.beforeCommit = beforeCommit;
  }
  stock(sku) { return this.levels.get(sku) ?? 0; }
  async take(sku, quantity) {
    const available = this.stock(sku);
    if (available < quantity) throw new Error('insufficient stock');
    await this.beforeCommit(sku, quantity);
    this.levels.set(sku, available - quantity);
    return { sku, quantity };
  }
}
""",
"reservations.mjs": """import { requestKey } from './keys.mjs';
export class Reservations {
  constructor(inventory) { this.inventory = inventory; this.entries = new Map(); }
  async reserve({ owner, requestId, sku, quantity }) {
    const key = requestKey(owner, requestId);
    if (this.entries.has(key)) return this.entries.get(key);
    await this.inventory.take(sku, quantity);
    const receipt = { owner, requestId, sku, quantity };
    this.entries.set(key, receipt);
    return receipt;
  }
}
"""}

REFERENCE = {
"keys.mjs": """export function requestKey(owner, requestId) {
  if (typeof owner !== 'string' || owner.length === 0 ||
      typeof requestId !== 'string' || requestId.length === 0) throw new TypeError('invalid identity');
  return JSON.stringify([owner, requestId]);
}
""",
"inventory.mjs": """export class Inventory {
  constructor(initial, beforeCommit = async () => {}) {
    this.levels = new Map(Object.entries(initial));
    this.beforeCommit = beforeCommit;
  }
  stock(sku) { return this.levels.get(sku) ?? 0; }
  async take(sku, quantity) {
    if (typeof sku !== 'string' || sku.length === 0 ||
        !Number.isSafeInteger(quantity) || quantity <= 0) throw new TypeError('invalid request');
    const available = this.stock(sku);
    if (available < quantity) throw new Error('insufficient stock');
    this.levels.set(sku, available - quantity);
    try { await this.beforeCommit(sku, quantity); }
    catch (error) { this.levels.set(sku, this.stock(sku) + quantity); throw error; }
    return { sku, quantity };
  }
}
""",
"reservations.mjs": """import { requestKey } from './keys.mjs';
export class Reservations {
  constructor(inventory) { this.inventory = inventory; this.entries = new Map(); }
  async reserve({ owner, requestId, sku, quantity }) {
    const key = requestKey(owner, requestId);
    if (typeof sku !== 'string' || sku.length === 0 ||
        !Number.isSafeInteger(quantity) || quantity <= 0) throw new TypeError('invalid request');
    const payload = JSON.stringify([sku, quantity]);
    const prior = this.entries.get(key);
    if (prior) {
      if (prior.payload !== payload) throw new Error('request conflict');
      return prior.promise;
    }
    const entry = { payload, promise: null };
    entry.promise = Promise.resolve().then(async () => {
      await this.inventory.take(sku, quantity);
      return Object.freeze({ owner, requestId, sku, quantity });
    });
    this.entries.set(key, entry);
    try { return await entry.promise; }
    catch (error) { if (this.entries.get(key) === entry) this.entries.delete(key); throw error; }
  }
}
"""}
