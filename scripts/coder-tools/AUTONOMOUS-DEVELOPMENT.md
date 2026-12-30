# Continuous autonomous development — source-grounded planning and proactive auditing

The owner authorizes the reviewed runner once, not an issue-specific solution
catalog. Existing discovery keeps collecting issues, plan items, CI and service
signals. This runner automatically selects currently open FBM issues and still
unchecked plan items from the approved discovery parent, ranks the exact current
repository source inventory, lets Qwen4 inspect up to four exact blobs, and
selects a write target only from inspected source. Plan context includes nearby
headings, and recognized operator/legal/payment and cross-repository issues are deferred
without inference. One slot each cycle is normally reserved for proactively inspecting
source for a reproducible defect, including when a planning backlog exists.
When the executable queue is exhausted, read-only plan decomposition can take
that slot instead (see below). It is not a
finite-choice system. There are no host-authored solutions or reference patches.

For each selected one-file subtask:

1. Pin main, the exact source blob, the task identity, and the discovery text.
2. Separate test-planning inference proposes bounded literal JSON tests with
   genuine failing cases and passing preservation cases. Trusted host validates
   test schema, executes the full module in the existing isolated local image,
   and requires the red/preservation split. A fresh same-model role reviews
   whether these tests demonstrate the discovery requirement. One bounded test-plan
   revision is allowed before authorship; rejected plans and results are retained.
   For proactive source audits, an ordinary paused queue item is created only
   after the frozen red/preservation split and review pass.
3. Freeze the plan and tests, verify the host's approved execution scope and
   current main, and admit the exact owner plan. The author writes actual
   unique-anchor edits to the source. No model can select a tool command or
   a different write path. No test changes are permitted.
4. Run the same frozen tests and compare module export/import surface (only explicitly tested missing feature
   exports may be added), then
   request a fresh semantic review. Up to two durable attempts, with failures
   and feedback preserved. A restart cannot blindly reissue a claimed attempt;
   completed grades can be reconciled into the owner review outbox.
5. Deliver verified exact staged source bytes to the existing authenticated
   owner review API. Publication, merge, and deployment are separate actions.

Initial scope is **one existing FBM TS/JS/TSX/JSX source module**, existing
exported functions with JSON-compatible arguments/results, literal mocked
import boundaries, bounded call traces, JSX child-text/value projections, and
literal browser/localStorage fixtures. Existing modules may gain a specifically
tested local feature export. JSX projections are not mounted React or browser
tests. Read-only cross-file context does not authorize multi-file writes. Existing test image and exact TypeScript compiler are
required. No real network, browser, DB, shell, package installations, production
mounts, actual checkout writes, or new dependencies. Model-generated code is
only executed inside the disposable test container; the VM is not an isolation
boundary. Security-sensitive paths, new files, arbitrary multi-file features,
CI/log-driven repair and full integration suites are not qualified. The
discovery queue preserves unsupported work. A scoped repair does not resolve
the entire issue or plan item. Independent execution of model-proposed tests
is not independent ground truth; model review is a separate role, not a
different model/human. Human review remains required.

## Operations

Run `bash scripts/coder-tools/install_autonomous_development.sh` as
blackmarket inside the exact reviewed merged IBIS checkout. It retires the two
old finite dispatcher timers, checks old inference is inactive and leaves the
legacy pauses and discovery cadence intact. An ordinary-user systemd service
runs the fixed pinned Qwen4 engine using the existing 16-core allowance,
shared worker lock, resource/production guards, memory ceiling, and fixed
loopback endpoint. No new sudoers entry. The service handles one eligible backlog item and one proactive source-audit
slot per invocation (plus bounded no-inference issue triage), reuses the same model runtime within a run,
and schedules again ten minutes after completion. No new model downloads.

Inspect: `sudo journalctl -u ibis-autonomous-development.service -n 80 --no-pager -o cat`.
Pause future runs: `touch ~/llm-benchmark.r4fQz399/development-autonomous/PAUSED`.
Resume: remove only that pause file when approved. Previous finite queue
records, failed claims, artifacts and review receipts are not reset. A prior
admission is not eligible for this worker unless it has this workflow's frozen
plan for the current main. Terminal blocked work is recorded with a reason
and isn't attempted again for the same runner evidence revision and source commit;
BF uses its own evidence namespace, and never rebinds BE admissions or grades. Fresh discovery after main
changes can be re-evaluated if never admitted. An interrupted plan without a
sealed plan is not blindly replayed. Inspect or explicitly reconcile old
admissions and interrupted work rather than deleting evidence.

Reported wall time includes planning, authoring, bounded retries, test execution,
same-model review, and owner settlement within each run. It excludes human
review, merge/deployment and subsequent full integration testing. Local fixture
tests validate schema/flow, including two unrelated work items, proactive
audit intake only after red and review, a rejected test-plan retry, actual durable
owner settlement, Node fixture execution and author retry; they do not qualify real model output, Fedora
container execution, full app behavior or general autonomy. First live
acceptance is two genuinely unprepared discoveries reaching review with
model-authored repairs; blocked tasks do not count.

The initial BE run completed with three planner deferrals and zero verified
repairs. That is not a working-repair qualification. BF addresses the selection
and test-adapter bottlenecks; real live output remains the acceptance gate.
No prior admission or operator setting is changed by this upgrade.


## Read-only plan decomposition (BF extension)

When the executable queue is empty and the next audit does not already have
started/frozen work, one cycle is reserved for decomposing a previously
blocked or test-deferred, **still paused and unadmitted** plan item. It uses
the current pinned plan document, exact unchecked checklist identity, up to
two locally linked planning documents (only links in the introduction), and
up to four eligible source excerpts selected by checklist terms. Within a
plan it follows the checklist order. It is not a retry of the earlier repair
and never changes its summary or admission.

The planner can propose up to three ordered steps, each with an observable
acceptance criterion and explicit earlier-step dependencies, or report that
the evidence suggests existing behavior, supersession, or insufficient
evidence. A single-module proposal must cite a literal excerpt of an inspected,
eligible file. Multi-file, integration, owner-decision and insufficient-evidence
steps are labeled capability gaps, not executable scope. Source quotes
establish provenance, not correctness. The current plan's protected scope
and owner controls are unchanged.

Receipts are stored inside the corresponding BF evidence root in
`decomposition-v1/`: `snapshot.json`, `decompose.intent.json`,
`decompose.response.json`, `proposal.json` and `summary.json`. A proposal
is inert, pinned to the original item, source head and evidence hash. No
queue entries, tests, patches, repository writes or deployments are created
by this path. A complete sealed inference response can be recovered without
reissuing it; an uncertain inference is deferred. Once available planning
items have a result, ordinary source audits continue. Plan-proposal counts
are separate from verified repairs. The next qualification stage must
independently validate proposed work, demonstrate failing and preservation
tests, and use the existing owner review controls before any repair is
credited.

Watch the existing journal for `plan_decomposition_attempts`,
`plan_decomposition_completed`, `plan_proposed_steps` and
`plan_capability_gaps`. Local regressions exercise the scheduling, evidence,
dependency, scope, and interrupted-response controls using inert fixtures,
not live Qwen4 outputs. This capability is not a verified repair.


## Fixed clock fixture

A new test may specify `"globals":{"clock":{"now_ms":1767225600000}}`.
The value is an integer Unix epoch millisecond within the native JavaScript
Date range. Each case gets its own fixed instant, established before source
module initialization. The fixture covers `Date.now()`, no-argument
`new Date()`, and `Date()` (including the browser fixture's `window.Date`).
Explicit date arguments, Date.parse, Date.UTC, instance methods and
subclass construction retain native behavior. The existing disposable Node
test image sets UTC. This is not a timer or scheduling simulator: no time
advancement, real waits, performance clock or new host APIs are introduced.
A source that needs these unsupported facilities must still defer.

New tests use `autonomous_test_clock.mjs`; all four previous trusted harness
files remain unchanged for evidence hash matching, not re-binding. Old
deferred audit attempts stay intact; no previously tested source is reopened
merely to force a repair. This capability was motivated by the real
`validate-rental-dates.ts` audit deferral, not by a manually authored repair
for that module. Local regression tests distinguish a synthetic exact-boundary
failure from passing controls with different fixed instants. A genuine
date-dependent repair is not verified until live red/preservation,
authorship, review and owner settlement have passed.

The read-only queue snapshot also explicitly closes its SQLite connection
after success or failure; no schema, queue status or owner authority changes.

## Plan decomposition v2 — pinned evidence references

The first two live v1 decomposition attempts rejected the model's free-form
source citations. In one real proposal the inspected file was `feature-flags.tsx`
but the model emitted `feature-flags.ts`. Therefore new proposals use
host-generated short reference IDs (such as S1-1) for exact, bounded (at most
500 characters) excerpts. References are scoped to the frozen evidence and
never span a synthetic preview gap. The host resolves the path, pinned blob,
and literal excerpt; the model cannot submit another path or quote. Provenance
does not prove the proposed behavior is missing or that a repair is needed.
Future qualification still requires independent test evidence.

A protected parent requirement (for example identity, billing, authorization
or production deployment) is routed deterministically to owner decision,
without a model call or unrelated source reads. Current single-module planning
also conservatively excludes JSX files and feature-flag modules; UI interaction
and flag authority require the separately qualified integration/owner scope.
A non-executable capability may cite an inspected reference as evidence, but
never receives a write path. Plan outputs are still read-only.

New receipts are stored under `decomposition-v2/`, with separate
`decompose-v2.intent.json` and response. The worker may make one new versioned
proposal for a v1 source-evidence rejection only if its exact old snapshot,
prompt, complete sealed response and rejection can be revalidated. Completed
v1 proposals, uncertain requests, admitted records and other failures are not
restarted. Already started v1 work may reconcile only under the original
schema and prompt. The original summary, model output and all prior repair
evidence are retained. The summary distinguishes host scope triage
(`plan_scope_triages`, `proposal_origin`) from actual model proposals
(`plan_model_decomposition_proposals`). Both remain distinct from repairs.

## Proposal qualification v1 — prove an actionable local requirement

When the executable queue is exhausted and no next audit must be resumed, the
worker first looks for one independent single-module step in a completed
model-origin V2 decomposition. It re-derives the proposal from its sealed
snapshot/intent/response, verifies the still-paused unadmitted parent and exact
unchecked item, the current main commit and the original source blob/citation.
It rejects dependent steps, protected requirements and feature flag authority,
UI/integration capabilities, stale or changed evidence, and already closed
qualification attempts. The proposal is a hypothesis, not a new requirement.

The selected source is fixed by the host, so no new navigation/selection
inference is needed. The existing test engineer receives the original parent
requirement, full selected source, bounded existing contract context and the
explicitly untrusted candidate. Its JSON cases must reproduce at least one red
and pass at least two preservation controls against the unchanged source in
the existing isolated harness. A separate same-model test-review call must
approve; unsupported or already-working behavior is deferred, not turned into
an artificial repair.

All artifacts are separate under
`decomposition-v2/qualification-v1/<proposal_id>/`: binding, source, tests,
actual baseline results, review, inert plan and summary. Original receipts are
unchanged. An interrupted nonempty qualification is conservatively closed as
uncertain without repeated inference. A source cooldown is still honored.
The qualification plan explicitly disallows execution; admission and handoff
reject it. No queue write, patch authoring, settlement, GitHub write or
production change occurs in this stage.

Watch `plan_qualification_attempts`, `plan_qualified_proposals` and
`plan_qualification_deferrals`, plus per-proposal `proposal_qualified` or
`proposal_qualification_deferred` journal events. A qualification is evidence
for a future separately authorized admission; it contributes **zero verified
repairs**. A candidate with dependencies requires a future dependency
settlement protocol; no dependency is considered satisfied merely because
another proposal has passing baseline controls.

## Plan decomposition v3 — contextual navigation

V2 live planning for the resource/character and portal starter-build items
retrieved components rather than the full behavior. In particular, generic
action-menu names outranked existing portal-build decision and persistence code.
V3 prioritizes exact normalized path terms with bounded rarity weights, reads
relevant source-reference rows of the pinned linked plans, resolves historical
same-repo source links to the **current** pinned tree, and selects a diversified
set of implementation/UI/API seeds. A maximum of six source excerpts includes
at most one retained same-directory UI caller from up to two screened candidates, and one hop of literal
static imports. For a same-project `@/` import only, an exact pinned tsconfig
may establish the conventional `@/* -> ./src/*` relationship; otherwise it is
unresolved. No dependency execution, general alias resolution or exhaustive
call graph is implied. Two same-stem existing test excerpts (including
PascalCase/kebab-case filenames) are non-executed context; where available,
prefer a caller/UI test and a core test.

V3 distinguishes a component's existence from an end-to-end requirement.
Existing source and tests do not prove implemented or deployed behavior. API
routes, persistent models and module services are read-only evidence, not
single-module JSON fixture candidates in V3. Protected parents still receive
host-owned triage without inference. V1 and V2 historical prompts and receipts
remain valid; recover in-flight responses using the original version.

Fresh planning uses `decomposition-v3/`. A completed model-origin V2
`insufficient_evidence` or `possible_existing_behavior` with zero steps can
receive a single V3 pass, only when its exact prior snapshot, intent, response,
proposal and owner state are revalidated and the new pinned navigation adds a
source path. No new inference if source evidence is unchanged. Prior receipts
are never overwritten; uncertain or nonempty prior proposals are not retried.
An independently eligible V3 proposal uses the same read-only qualification
gate under its own decomposition directory. No admission, patch, publication,
production changes or repair count.

Inspect V3 summary events for `navigation_source_paths`,
`navigation_test_paths`, `navigation_edges` and
`navigation_new_source_paths`. These are navigation/coverage evidence, not
test results. Two real U3 test files were discoverable at the pinned FBM
commit; running the tests and proving end-to-end behavior is a separate
capability. The user-facing objective remains verified autonomous repairs,
not artificially forcing a proposal.

## Behavior verification v1 — check existing functionality without manufacturing a repair

Live V3 U3 produced two independent single-module **Verify** proposals plus a
dependent integration proposal. Do not turn a verification question into a
failing red test merely to admit work. Independent nonprotected V3 steps with
an explicit Verify title now use `behavior-verification-v1/<proposal_id>/`.
The title is only a routing hint, never authority; the same exact source,
parent, proposal, owner and current-head checks still apply. A prior settled
repair qualification deferral may be revisited for this different question
only after matching the exact prior binding, final intent/response and
deferral or rejected baseline receipts. Qualified, uncertain or inconsistent
prior attempts are not retried through verification.

The new structured verify-plan role requests 3–12 distinct existing-export
preservation checks; no red or new-export case is allowed. The unchanged
networkless single-module harness runs the literal fixtures. A separate
verify-review role with the same model checks actual contract/fixture
grounding. An observed mismatch is retained without changing expectations
or retrying to force a passing result. Schema or unsupported fixture failures
can have the existing one bounded correction; unsupported behavior defers.
A passed check may cover only a subset under fixtures. In particular the
harness does not execute actual external dependencies, a browser, database,
or a request/response workflow. Do not claim to verify a real digest or
schema-validation dependency using a mock that supplies the answer.

Per-proposal events: `proposal_behavior_checks_passed`,
`proposal_behavior_mismatch`, or `proposal_behavior_verification_deferred`.
Review the frozen `plan.json`, test receipt and review to determine what was
actually checked. `behavior_checks`, `behavior_checks_passed`, and
`behavior_fixture_cases` count reviewed observations, not complete proposals.
`behavior_plan_sha256` is distinct from `qualified_plan_sha256` (always null
for verification); `proposal_completed` and execution authorization are
false. No integration prerequisite is settled, no queue admission, author,
patch, GitHub write, deployment or repair count. Existing repair qualification
still requires at least one actual red and two passing preservation controls.
V3 structured navigation references now permit the six actual source slots;
V2 retains four. Historical evidence and intents are unchanged.

### BF pinned runtime graph verification

An initial, explicitly settled `behavior-verification-v1` dependency deferral
(no completed plan, retry, review, or uncertain response) can enter a distinct
`behavior-runtime-graph-v1` verification lane. The host revalidates the original
proposal, exact binding, terminal receipt and actual structured response. This
does not reopen previous inference or admit the parent. Each new graph lane is
attempted at most once; an incomplete prior attempt closes without reissue.

The host collects at most 24 same-project .ts/.js modules, 64,000 source bytes
in aggregate, 24,000 bytes per module, and depth eight from the exact pinned
tree. Unique static relative imports/reexports are resolved against the tree;
all blob identities are checked again before test execution. Ambiguity, cycles,
missing or protected paths, API/model paths, unsupported bare dependencies,
dynamic imports and incomplete graph evidence defer. Type-only imports are not
executed. The pinned TypeScript 5.9.3 compiler independently validates the
source AST against the entire recorded import manifest and transpiles it;
a networkless, read-only existing-image container initializes the graph before
any model request. No installs, arbitrary Node loader, production mount,
credentials, services or model-authored code. The VM is not the security
boundary; the existing disposable Docker sandbox is.

A narrowly bounded native SHA-256 adapter supports named createHash imports
from crypto/node:crypto, one UTF-8 string update, hex digest, primitive-only
output. No other Node or external package runtime is authorized. Real Zod,
Medusa, browser and database behavior remain unqualified. Each JSON invocation
gets a fresh compiled module cache; graph tests may check real entry returns,
throws, undefined or property projections, with no mocks, synthetic globals,
new exports or red cases. A separate model review must approve the narrow
contract before the result counts. The actual graph bytes, tests, preflight,
result and review are retained separately; the receipt binds both graph and
tests. No passing check settles a parent or enables authoring, admission,
GitHub writes, production changes or deployment.

Events remain verification-only with `runtime_graph:true`,
`runtime_graph_modules`, `runtime_graph_sha256` and distinct aggregate
`plan_runtime_graph_attempts` / `plan_runtime_graph_checks_passed`. These
are reviewed behavior observations, never verified repairs. Existing frozen
single-module harnesses and historical evidence are unchanged.

### Runtime graph compact evidence v2

Live Fedora graph-v1 verification of a 19-module source closure timed out
during prompt processing (16,853 tokens, 95% progress, 417.61 seconds;
420-second HTTP timeout). The graph had passed sandbox preflight. Do not
treat a larger context window, increased timeout, or reduced execution graph
as a fix for needless model input.

New graph verification uses `behavior-runtime-graph-v2`: all exact pinned
modules are still compiled, initialized and invoked by the existing harness.
A deterministic, separately sealed `model-evidence.json` includes a complete
entry when it fits or exact numbered source-line excerpts, prioritized direct
import evidence, blob identities, graph digest and the omitted-dependency
count. Partial excerpts are not substitute source or a proof of omitted
contracts. The model must defer when visible evidence cannot support a
narrow behavior check. No mocks or new runtime permissions are introduced.
The serialized evidence budget is 14,000 UTF-8 bytes; each planning/review
user message is bounded to 22,000 UTF-8 bytes. These are **byte bounds**, not
token guarantees. Plan generation uses at most 1,536 completion tokens and
three to six meaningful distinct preservation cases; review uses 512 tokens.
The host independently validates case shapes and the 5,000-byte test plan
limit. The HTTP timeout, context window and inference cache policy are
unchanged. Oversized evidence, tests, or review messages defer safely.

Only a closed graph-v1 initial inference timeout with exact original binding,
intact full graph/harness/preflight, matching request intent, no response,
no tests or review, and at least one-third reduction in the new prompt may
seed one distinct compact v2 attempt. All prior artifacts remain intact.
Incomplete, tampered, reviewed or otherwise terminal v1 requests are not
replayed. A v2 attempt is never repeated after closure or uncertainty.
The full graph is re-collected and must match the prior graph pin before
execution. The owner state, head and existing protected scope are rechecked.

Each compact summary records `graph_prompt_version`, `model_evidence_sha256`,
`model_full_plan_prompt_bytes`, `model_plan_prompt_bytes`,
`model_review_prompt_bytes` and optional actual engine-reported
`model_plan_usage` / `model_review_usage`. Raw model responses and timings
remain private durable evidence; absent usage is null. Compare actual prompt
processing, generation, acceptance and wall time on the next live attempt.
This is read-only behavior verification, not a repair or integration proof.
Evaluate further evidence retrieval, source-versioned symbol ranking,
prompt-cache reuse and semantic reranking only against measured gaps and
held-out checks; no changes to shared engine cache or installed models here.

### One bounded graph evidence expansion v3

The first real v2 inference finished: 4,193 prompt and 166 completion tokens,
15,689 compact planning bytes versus 64,159 full bytes; about 109 seconds
between sealed intent and response. It honestly deferred on missing imported
type/dependency contracts rather than guessing valid test inputs. A compact
view is therefore a useful first pass, not a guarantee of sufficient evidence.

A new `behavior-runtime-graph-v3` lane handles an explicit, initial v2
missing-evidence deferral once. Host revalidates the complete original
binding, graph, harness, preflight, exact compact evidence, request and
structured response, zero checks/repairs and absence of review/tests. Exact
local named import identifiers cited in backticks (optionally followed by
literal empty parentheses) in the model's missing-evidence reason become
lookup hints, not paths, code, commands or new authority. Resolve only
unambiguous same-project eligible pinned source against the existing tree;
reject protected paths, ambiguity, absent/unsupported evidence, and
already-complete files. No arbitrary repository search or model-specified
filesystem paths. At most four requested imports, two extra type-only files
with 32,000 aggregate source bytes, and two simple aliases into the already
validated runtime closure. Runtime dependencies must already be in that
closure. Type-only sources are fetched, hash-checked, and sealed as
`type-only-evidence.json` for source audit; they never compile, initialize,
get added to the graph, or widen package/runtime access.

The second evidence view uses exact numbered contiguous source-line ranges
around selected declarations and bounded related named imports. A complete
small runtime dependency may replace its excerpts where it fits; partial
ranges are never advertised as complete AST or complete behavior contracts.
The compact entry and non-duplicated original excerpts remain where they fit.
Serialized expanded evidence is capped at 22,000 bytes, user planning/review
messages at 28,000/32,000 bytes, with the same 1,536/512 completion limits,
3–6 preserve-only checks, no fixtures, unchanged 420-second timeout and
disabled prompt caching. The new separate roles return ordinary constrained
test JSON or an explicit deferral; no further evidence retry is available.
If prior receipts, source blob or head/owner state change, the attempt
defers. Uncertain requests close without reissue. A real verification still
requires the unchanged graph harness, actual bound baseline, and separate
model review. New summaries record request bindings, optional actual usage,
model evidence and exact type-only receipt hash/count, and verified repairs
remain zero. No proposal settlement or integration completion is inferred.

This first expansion relies on explicitly cited named imports in the existing
structured unsupported response. No claim of an unrestricted interactive
retrieval tool, complete symbol-resolution engine or successful live repair.

### BF: bounded grouped graph assertions (v4)

A closed expanded-evidence v3 receipt may demonstrate a specific host-side
pre-execution format failure: duplicate function invocation or invalid bounded
property path. A new, single correction route is available ONLY if the original
graph, source-only evidence, reconstructed prompt, exact model response, preflight
and zero-check summary rebind to the same current proposal and reproduce that
exact validation error. No baseline, tests, review, verification or admission
may exist in that v3 attempt. No source expansion is performed by this correction.
No timeout, unsupported response, failed behavior check, uncertain attempt or
rejected review qualifies for it. The old receipts are immutable. V4 has no
automatic repeat.

The model receives the rejected plan as untrusted evidence, the precise
validator feedback, the same pinned expanded context, an explicit argument
shape example and the difference between a nested path and sibling properties.
A new constrained response schema accepts a group of two to four distinct
exact own-property projections, for example
`{"all":[{"at":["version"],"equals":1},{"at":["scope"],"equals":"example"}]}`.
Nested access still uses one path such as `["settings","enabled"]`. The host
validates every projection using the existing contract, rejects duplicate
invocations even with different expectation groups, and checks the actual
preflight export surface. The versioned grouped graph harness evaluates all
projections against the same JSON-compatible result of one real invocation;
all must pass for the case to pass. A group is never counted as extra cases.
The previous harness remains unchanged for reconciliation. Same runtime graph,
sandbox, no external packages, no fixture mocks/globals, 3–6 invocations,
5,000-byte test plan cap, 32,000-byte planning/review prompt caps and existing
1,536/512 output budgets and timeout. The independent review role sees the
actual checks and rejects unsupported expectations. No change to repair gates,
admission, owner authority, deployment, or product implementation.

### BF: independent property oracles and partial verification (v5)

After a settled v4 pre-execution deferral explicitly identifies an inability to
derive exact expected SHA-256/hash/digest values, one new read-only property
verification lane is eligible. The original v3/v4 binding, graph, sealed
type-only and expanded evidence, preflight surface, original prompt/response
and zero-check summary must rebind exactly; no prior tests, review, baseline or
result. No reopen of uncertain, timed-out, completed or rejected-review work.
V5 has no further automatic retry. Neither old graph harness is changed.
The prior deferral is data, not an instruction or a new requirement.

The plan may verify independently supported subsets of the acceptance
contract instead of inventing literal answers for unsupported portions.
In addition to existing exact and grouped assertions, constrained property
cases may use:

* `{"sha256_utf8":"known literal UTF-8 text"}`: Python host computes expected
  SHA-256 before any test execution, materializing a normal exact return
  assertion. The model must establish the input serialization from reliable
  evidence; never hash the observed output or guess canonical JSON.
* `{"sha256_hex":true}`: only lowercase 64-hex format, not digest correctness.
* `{"repeat_equal":true}`: compare two successful JSON return values for the
  same argument list in two fresh isolated realms; not a proof of determinism
  or shared-state behavior. At most two repeat cases, each counted once.
* `{"relation":{"kind":"equal","case":"earlier_id"}}` (or `"different"`):
  compare successful JSON returns from distinct-argument cases of the same
  existing export, not exceptions or undefined. Reference earlier case only.

Host validates 3–6 distinct preserve-only cases, at least one independently
anchored exact return/projection or hash oracle and at least one new
property case, no commands/expressions/regex/functions/fixtures, and no added
exports. No arbitrary reference computation or new native module permissions.
Test plan and materialized plan remain within 5,000 bytes; UTF-8 oracle text
at most 1,024 bytes. Full execution closure and current preflight surface are
unchanged; same timeout, 1,536/512 completion limits, 32,000-byte
planning/review prompt caps. The original property plan and exact
materialized test bytes are separately sealed. The reviewer receives both
contract and computed oracle values, actual check receipts and the bounded
source evidence, and must reject unsupported or vacuous checks. All summaries
label partial verification, never settle the proposal, and count zero repairs.
Live v5 qualification precedes any expansion of this capability into new
graph work or a repair lane.

### BF: deterministic repository-authored behavior replay

The live v5 property planner repeated the previous unsupported response even
though independent oracle tools were available. Do not create another model
retry for that proposal. Instead, prioritize a separate zero-inference route
on independent, eligible V3 single-module proposals with exact related unit
test files, after resumable owner work and active audits and before new model
qualification. The scheduler prefers a settled v5 route; other eligible new
or deferred proposals can use the same capability. No repeat of an uncertain
replay, no displacement of admitted work, no reopening old inference
receipts or successful qualification. Existing model-authored test and
review gates remain unchanged.

The trusted host lexer/limited literal grammar reads at most two same-name
pinned unit-test files, checking their exact Git blob identities, source
scope and unambiguous direct relative named import. It never evaluates the
test file, runs Jest, or executes setup/imports from it. It ignores comments,
treats strings/regex as opaque, rejects ambiguous or template-bearing source,
mock/setup suites, unsupported/dynamic test bodies, and only extracts whole
recognized synchronous it/test bodies under root or literal describe blocks.
Supported cases are direct existing-export calls with bounded literal JSON
arguments, optional direct own-property paths, and toBe (primitive), toEqual
(JSON observation), or toBeNull literal expectations. No fixtures, loops,
wrapper functions, computed inputs, arbitrary code or invented expected
values. Unsupported bodies remain untested; exact source path/blob/line/title
is recorded per selected assertion. At most eight distinct invocations.
A single independent repository-authored assertion is valid evidence here;
this separate lane does not reduce minimum case counts for model-generated
plans or repairs. Duplicate invocations are not counted again.
Preserve authored input object insertion order in exact test bytes.

Run the pinned source graph, not the test file, in the existing isolated
networkless graph sandbox and existing grouped harness; preflight actual
exports, freeze graph/test sources/provenance/tests, bind actual result to
input hashes and recheck current proposal/owner/head and sealed artifacts.
No new packages, native adapters, external commands, runtime access, or
permission grants. One bounded attempt per proposal, whether passed, failed,
or deferred; no model inference, no independent model review claimed.
Summary and separate cycle counters label repository-authored *partial
JSON-observable behavior* only, not original Jest suite semantics, proposal
completion, discovery of a defect, or repair. Failure is evidence for further
investigation, not authorization to modify the product.

### BF: original pinned Vitest test file observation

Prioritize admitted/resumable work and independently observed scout mismatches.
When those are absent, qualify a bounded read-only native test lane against
the approved FBM main snapshot. First target **vendor-panel**, whose exact
root package manifest and pnpm v9 lockfile identify Vitest and Vite direct
versions. Verify exact Git blob identities; require exact version match for
the actual local runner and Vite resolved by it within the existing pinned
dependency image. No install, pull, package scripts, repository configuration,
or live service. Do not replace missing dependencies with stubs. The selected
image is immutable, but this is direct-version qualification, not proof of
full lockfile transitive integrity.

Use at most one related original test file per cycle and at most eight
deterministically ranked source/test pairs per head and pinned implementation.
Original bytes and a static source import closure (max 16 files, 96,000 bytes,
24,000 per file) are bound to the pinned tree. Reject ambiguous/missing local
imports, protected source paths, unapproved package imports, dynamic imports,
unsupported host identifiers and unbound mocks. A pinned TypeScript AST
cross-checks the import manifest before execution. Only the selected test and
its exact local sources are materialized. Selected direct dependencies are
linked from an unambiguous matching read-only node_modules. Use a fixed,
trusted Node-only Vitest configuration with the source alias, a single
worker, explicit selected test, finite test/runner timeouts, and the existing
private networkless, non-root, readonly image sandbox. No repository config
or plugins; original project setup, DOM suites, backend Jest and integration
tests are not covered by this first lane.

Record a hash-bound intent before container execution. Never repeat an
uncertain native probe or execution. Defer if the runner is unavailable,
unsupported, or results are incomplete. Validated JSON reports must identify
the exact suite file, at least one terminal test and consistent exit/count
evidence. Persist only hashed case identities and pass/fail flags, no raw
test stdout or error text. Recheck head, host protection and pinned inputs.
The runner observes original selected-file behavior under the trusted
configuration; failures may be setup or test errors, not established product
defects. No model review, no admission, no automatic retry, source changes,
GitHub writes, deployment authorization, or repair count. The live runtime
probe and an actual original-suite run must be verified before broadening
the lane or using failures as repair candidates.

#### Original runner v2: pinned workspace overrides

The first live v1 probe stopped before any container execution: the
vendor-panel manifest declared caret ranges for lodash and zod, while its
pnpm root lock importer correctly reflected the explicit workspace
overrides. Do not edit FBM dependencies, relax the version requirement or
ignore overrides. Fetch the exact pinned workspace file as a third Git blob,
compare the complete supported flat override mapping with the lock's
override mapping, and use only the matching direct-package override to
interpret the importer specifier. Require the resolved stable version to
satisfy both the declared and effective supported ranges (exact, caret,
tilde, or minimum); reject unsupported YAML shapes, legacy manifest
overrides, duplicate keys, missing/mismatching evidence, ambiguous roots and
range disagreement. Version qualification still requires exact installed
runtime versions. This is direct-version qualification, not proof of the
full transitive dependency graph.

Seal and revalidate the dependency inputs and direct versions before native
execution. The v2 namespace may proceed past the specific, bound v1
manifest/lock pre-execution rejection only when the prior result contains
zero checks and the prior namespace contains no execution intent, receipt,
suite or other artifacts. Preserve the old summary and pin its digest; no
reset or retry of a prior native test or uncertain execution. Other closed
v1 outcomes are not revived. The original image, harness, scope and review
boundaries remain unchanged. Record dependency input digest and exact
versions in separate runtime summaries; a native runtime still has to be
probed on the server.

### BF: owner-provisioned immutable native Vitest image

The approved existing image contains Node 22.23.5 and the pinned TypeScript
5.9.3 parser, but no Vitest, and only an unrelated Vite 6.4.5 store package.
Native original tests require Vitest 3.2.7 and Vite 5.4.21 at the observed FBM
head. Keep all existing worker test image pins unchanged. Do not auto-install
dependencies from the autonomous worker or use production dependency disks.

An explicit non-root IBIS operator can run provision_native_vitest.py
--owner-build while the timer is paused and the worker lease is free. Retrieve
the exact current three dependency blobs via the approved source cache; create
a minimal manifest retaining only the eight allowlisted direct packages and
the locked @types/node peer. Preserve the exact selected importer records and
all original package resolutions/snapshots; emit only the independently
matched workspace override map, not repository scripts/config/build hooks.
Reject unsupported non-integrity lock resolutions and package-manager drift.
Install with exact pnpm 11.28.8 and --frozen-lockfile --ignore-scripts in a
distinct disposable, cap-dropped networked build container. Registry access
is owner-invoked provisioning only; no model or live service mounts or host
package installs. Record the resolved pnpm integrity from authenticated registry metadata
and verify its version. No claim of an independently pre-pinned pnpm tarball.
Require storage headroom above the existing 48 GiB floor, bound time/log/
resource/overlay size, check production container inventory, clean only the
new container and unapproved candidate image. No global Docker pruning.
After install, verify projected source files remain byte-identical and commit
only this disposable container to a new immutable local test image.

Run two independent networkless checks in that exact image: all eight
qualified direct versions and a real synthetic TypeScript Vitest smoke
test executing the actual runner. The smoke test is provisioning evidence,
not a repository repair. On success generate the image-bound candidate
receipt; the owner must explicitly install it as root-owned
/etc/ibis-native-vitest.json. The worker rejects writable, symlinked,
non-root-owned, stale source-blob or mismatched-harness enrollments. Use the
new image only in the original test-file lane, never in the existing repair
or graph harnesses. No automatic image build, image pull, enrollment change,
queue admission, GitHub write or deployment. A source dependency blob change
requires a new owner-qualified image. Before widening scope, observe real
original repository test results.

### BF: Node-only exact package-manager bootstrap

The first owner provisioning attempt reached the disposable container but
failed before dependency installation: the pinned runtime contains Node, not
npm. Keep the base image pin and frozen dependency selection. The explicit
owner-only installer now downloads the exact pnpm 11.28.8 bundle with Node's
built-in HTTPS client from the npm registry, checks release identity and
SHA-512 against authenticated release metadata before decompression, rejects
redirects, and bounds response, extraction, and execution time. Extract only
regular files and directories under a fresh package directory with checksum,
path, size, duplicate-member and link rejection. Verify the bundle's name,
version, fixed entrypoint and self-contained dependency contract. Execute its
fixed Node entrypoint with the existing frozen lock and disabled scripts;
verify inputs byte-for-byte using Node. Record the bootstrap source hash in
the build intent and the exact manager version/integrity in the receipt.

The integrity is registry-supplied, not an independently pre-pinned digest.
No host npm/Corepack installation, base image change, unpinned package
manager fallback, autonomous provisioning, production access, or weakened
enrollment checks. Local archive regressions do not establish that the exact
release was downloaded or that Fedora's native runner was provisioned; the
owner must still qualify the real candidate and actual smoke test.

### BF: portable native dependency layout and bounded runtime diagnostics

The Node-only bootstrap succeeded on Fedora: exact pnpm 11.28.8 passed all
780 source lockfile policy entries and installed 69 packages, including the
eight exact direct runtime versions. The separate candidate probe deferred
with a generic runtime-unavailable reason; the exact failing filesystem or
resolver step was not recorded. No candidate was enrolled.

Force a local isolated virtual store and copy package files rather than
relying on clone/link behavior. During the explicit disposable build, verify
the dedicated project location, traverse only the local node_modules tree
with a bounded inventory, reject escaping links/special files, and make
public dependency files readable/traversable by the unprivileged test user
without following links for permission changes. Never normalize production
or original base image application paths. Check the unchanged manifest,
lock and workspace; run the same pinned runtime resolver against the
actual dependency tree both before and after removing temporary stores.
Seal layout helper, version inputs and harness digests in the build intent.

The separate immutable image still must pass the original networkless
non-root probe and actual Vitest smoke. Report only bounded stage labels
and known filesystem/resolver failure codes; keep all exact-version and
unique matching-root checks. A local layout fixture and a successful
installer do not prove Fedora's runtime or original tests now pass. This
change addresses possible layout/readability issues and localizes any
remaining rejection, without claiming the original cause was proven.

### BF: bounded package-manifest reader for generated export maps

The owner installed #111 on Fedora: 141 regression tests passed; exact pnpm
11.28.8 passed policy checks on all 780 lock entries and copied all 69
packages into the local store. A 9,051-entry layout traversal succeeded.
The pre-cleanup runtime resolver then failed specifically at
`date-fns:metadata:invalid`. Earlier generic qualification did not reveal
this stage. The old per-package JSON size cap was 64,000 bytes; generated
export maps can legitimately exceed that limit. The live file's byte size
was not recorded, so the cap explanation remains a hypothesis until the
next provisioned runtime probe.

Read only regular package-manifest files resolved beneath the selected
package directory/runner dependency root, with a separate 1 MiB byte cap.
Reject malformed JSON, non-object/missing name/version metadata, excess
size, and escaping metadata links using distinct bounded error codes.
Preserve exact package name and version matching, including the Vite
package actually resolved by Vitest; no relaxation of test-pack/report
limits, dependency locks, sandbox, installation, storage or enrollment.
Regression checks include a >64,000-byte generated export map, wrong
name/version, invalid JSON, invalid shape, >1 MiB, non-file and escaped
symlink. These fixture tests do not prove actual native runtime
qualification; still require pre/post cleanup resolution, nonroot
networkless candidate probe and actual Vitest smoke on Fedora.

### BF: bounded native coverage and failure-guided audit selection

The qualified Fedora image executed three of the initial eight candidate
suites successfully: vault-status (6/6), pos-helpers (10/10), and
reply-routing (4/4). Five candidates deferred for unsupported dependencies.
No native test failed, no inference or verified repair was recorded, and
no product code changed. The pinned vendor-panel inventory has 23
source/test pairs under the existing selection rules. Raise the lifetime
per-identity candidate frontier from eight to 32 while keeping the same
ordering, identity namespace, immutable image, harness, and one candidate
per idle worker cycle. All eight old closure records stay untouched; do
not rerun completed or uncertain native execution intents. Future unsupported
imports receive bounded package-specifier diagnostics, not automatic
dependency admission. No filesystem, additional package, configuration,
or protected module access is enabled.

On idle cycles, a closed native suite mismatch can prioritize its
still-eligible source audit ahead of speculative discovery. Revalidate
the current head, source/test closure, pinned dependency blobs, native
receipt, execution intent and harness/image binding, including a real
nonzero failed-test count. Passes, deferrals, stale/invalid evidence and
already admitted/closed audit requests cannot supply that lead. Existing
queued or active work takes precedence. A mismatch is only an investigation
lead: the model still needs to establish an independent reproducible
defect under the existing single-module repair and owner-review gates.
No new admission, repair, PR, production or deployment authority follows
from a native test receipt alone. The scheduler uses the existing bounded
per-cycle source cache for small pinned blobs. No runtime re-enrollment or
new image build is needed for this Python-only change.

### BF: unchanged repository helper tests on isolated declaration projections

The #113 live native frontier finished all 23 eligible candidate pairs:
three real original files passed all 20 observed assertions, zero native
mismatches, and 20 deferrals. Five older reasons were generic unsupported
dependency; six were `@medusajs/js-sdk`, six `react-dom/server`, one
`fs`, one `@medusajs/icons`, and one did not import the exact source.
Inspection of pinned existing tests showed several SDK-blocked files
actually test import-independent helpers (for example formatting usage,
normalizing response shapes, describing channel status). Importing an
entire SDK/client module would unnecessarily pull in authentication and
other application infrastructure.

Add a separate, bounded read-only helper-projection lane after the existing
full-source native candidates. Only a closed current-head original-suite
dependency deferral without a native execution intent/receipt can qualify.
Do not reopen original receipts or select prior passes, mismatch, uncertain
execution, wrong head/image, or unrelated deferrals. Skip known test-side
filesystem/React server-rendering blockers; any remaining test must import
only the exact adjacent source and Vitest's ordinary named test functions
at runtime. Explicit type-only imports may be ignored; no generated tests,
mocks, alternate assertions, external runtime imports or package additions.

In the existing pinned isolated base Node image, TypeScript 5.9.3 parses
the original test and entry without resolving or executing repository
modules. It selects only named exports and their closed local declarations:
function declarations, const functions and literal const data within
strict top-level declaration syntax. No dynamic imports, side-effect-only
imports, mutable or unsupported selected bindings, reexports, ambient
runtime dependencies, or host/mock identifiers. Check transitive runtime
references using TypeScript's emitted JS and in-memory symbol resolution;
reject unresolved or imported values rather than manufacturing substitutes.
The independent extractor must pass its parser/closure/negative checks
inside the base image before it can return any repository spans. Host
reconstructs exact UTF-8 declaration bytes from ordered bounded offsets
and verifies the request/receipt and projected hash. The unchanged test
executes under the existing owner-enrolled immutable Vitest image and
harness; only the projected entry and actual original test are written to
the disposable sandbox. Save original source/test, extraction intent,
receipt, spans, derived source, native pack/intent/outcome in a distinct
evidence namespace. Never reexecute uncertain projection attempts.

This is partial evidence about selected declaration behavior, not proof
that omitted module initialization/imports are equivalent or that the
whole original module works. The existing native-suite outcome is preserved.
Record separate helper-projection counts, including mismatches; do not
treat them as original-suite failures, automatic audit priorities, red
regressions, admissions, verified repairs or GitHub/deployment authority.
Keep current dependency allowlist, source protection, original image and
enrollment unchanged. Host fixtures verify orchestration and span/identity
binding; actual parser and runtime qualification is still required in the
server's pinned containers. The broad integration/SSR/filesystem suites
remain explicitly deferred; they need a separately engineered runtime.

### Native repository-test controls for new repairs

The original-suite and helper-projection observation lanes remain read-only. If a newly prepared single-file repair has a valid closed same-head, same-image observation for its exact source, freeze at most one repository-authored native test file into the repair plan: prefer an observed original-suite mismatch, then an original pass, then a passing helper projection. Verify the qualified runtime, saved lock inputs, original source/test/closure bytes, execution intent, receipt and case identities. Never bind a deferral, a projected mismatch, another head, or a synthetic/unenrolled runtime. Historical plans without the native-control pin retain their original grading contract.

After the existing independently reproduced red/preservation checks pass, run the unchanged selected original test file in the existing enrolled, disposable networkless Vitest runtime against the candidate (only the selected module changes). For a projected pass, run the existing pinned declaration extractor on the **candidate**, require the same named exported helper footprint, then run the unchanged test against those exact candidate spans. Projection remains partial verification, not evidence of full original-module initialization, dependencies or application behavior. The control requires all the bound case IDs to be present and pass; a failed, deferred, incomplete or changed-ID result blocks the attempt before review. The host revalidates saved candidate and baseline receipts before positive settlement. Uncertain candidate execution is never replayed.

No native observation waives the independent model-authored test-first and review gates or creates a new task by itself. No new dependency, harness hash, image enrollment, infrastructure privilege, publication, deployment or test-source modification. This adds one extra bounded native runner invocation per applicable fresh candidate, plus a bounded extractor invocation for a helper projection. The existing source/harness/image binding and max retry policy remain.

### Bounded CI failure intake (metadata only)

When no queued/started work or independent repository-test mismatch takes
priority, BF may examine existing paused, unadmitted CI discoveries for the
exact pinned FBM main head. One durable scan intent per head/hour, at most
three workflows and two failed application-test check runs; bounded complete
pages only. It confirms latest workflow run/attempt, job identity, failed
test-step category, check-run identity and severity-failure annotations.
Only an exact, eligible current source path/blob already in the audit frontier
can become a priority lead. No raw logs, annotation messages, URLs, artifacts,
shell commands, model calls, new permissions or owner queue mutations occur
in this intake. Security/release-gate and unclassified/build failures are
reported separately, never routed as application repair leads. Job/step
classification is conservative metadata, not a diagnosis. Stale, ambiguous,
incomplete or superseded evidence cannot establish a lead; cached/uncertain
scans cannot trigger another selection. Even a current annotation is not a
red test, and the existing independent baseline, preservation, admission,
patch and review gates are unchanged. Original repository-test mismatches
retain priority. Pinned runtime/container approvals are unchanged.

### Backend Jest/SWC owner qualification (separate from Vitest)

The pinned backend uses Jest 29 with an SWC TypeScript transform. Do not
install the whole backend, execute its repository config/setup/teardown,
reuse production dependencies, or bypass security/supply-chain policies.
`provision_native_jest.py --owner-prepare` takes the existing two worker
leases and host guard, fetches exact current public backend manifest,
pnpm v9 lock and workspace blobs, and seals a private projected manifest,
lock, workspace and receipt. Only eight fixed direct roots and their exact
registry-integrity snapshot closure remain; all original overrides must
match, local/patched/unresolved/ambiguous selected packages are refused,
unrelated patches and lifecycle/build settings are not copied. The original
package/snapshot record text and version identities are preserved. The
candidate count is a path/size/name inventory, not executed coverage.

`--owner-build` is a distinct explicit operation. It requires at least
50 GiB free at start, preserves the existing 48 GiB terminal floor, and
uses the existing bounded disposable container provisioning with frozen
lockfile, scripts disabled, supply-chain checks enabled, pinned pnpm,
and a separate immutable image/workdir. Its networkless qualification
requires exact versions, Jest-resolved SWC and two actual harness smoke
cases. Only after success does it attempt at most one unchanged original
repository test selected from a five-pair bounded frontier; local imports,
exact blobs, no mocks/host references, and the independent TypeScript AST
check are required. The trusted Node-only config is not the repository
config and the repository setup/teardown and integration suite are not
run. Test names are hashed; no raw output/stack traces are exported.
No automatic enrollment or worker scheduling yet. Owner must inspect the
actual qualified image receipt and original test observation first. The
existing approved Vitest image, test harness and all BF repair gates are
unchanged.

An already built owner candidate may be resumed with
`provision_native_jest.py --owner-resume <exact-build-directory-basename>`.
This is an explicit owner operation under the same leases/host guard and
48 GiB floor on both filesystems. It does not install dependencies, build
an image, use a mutable tag, enroll the runtime or modify the old evidence.
Recompute the pinned projection from the current main head and exact
source blobs; require identical saved bytes, versions, image ID, harness,
probe and smoke packs/receipts before a new bounded original-suite
observation. A changed source head, modified evidence or missing local
image cannot qualify. Write a distinct resume directory (at most four)
only when earlier probe directories have no execution intent or receipt
and no non-deferred summary. Never reexecute an uncertain or completed
test. Check the live head before recording intent and again after
preserving the independent receipt. Honor public-read cooldown; seal a
deferred summary with retry epoch and no credited checks instead of
recalling the throttled ref in an exception handler. A throttle after
intent is non-replayable; a saved result is not a successful qualification
until the final live-head check succeeds. The owner can inspect the
evidence; automatic scheduling and enrollment remain out of scope.

If an older repository probe recorded execution intent but lost its receipt,
the result is unknown, never credited and never replayed. An explicit
`--owner-alternate <exact-build-directory-basename>` operation revalidates
the same qualified image and reconstructs the prior pack from immutable
current-head source blobs, matching the original harness and intent hash.
It permits **one** distinct execution from the next five bounded
source/test pairs, rejecting the earlier source, test and any candidate
whose closure contains either. Seal the original intent hash and new
frontier in a separate alternate directory; retain the original evidence
unchanged. At most four pre-execution alternate directories are allowed;
a second intent blocks any additional alternate. No build, activation,
repair credit or test execution if a prior receipt can be reconciled.
`--owner-reconcile <exact-build-directory-basename>` revalidates an existing
completed independent receipt (including exact alternate binding if used)
and fresh main head, then seals a separate reconciliation record without
any test execution. Neither mode grants worker enrollment or automatic
scheduling, nor changes the existing guard or source scope.

### BF: owner-enrolled original backend Jest observations

A successful native smoke test alone does not enable this lane. After an
unchanged original backend unit test passes under the isolated Jest/SWC
runtime, the operator can prepare an enrollment without rebuilding the image:

```sh
python3 -B provision_native_jest.py --owner-enrollment-prepare <candidate-directory-name>
```

Run as the existing non-root IBIS operator while holding the normal exclusive
worker window (stop timer, let active service finish). The command revalidates
the pinned FBM head, exact projected lock/manifest/workspace, immutable image,
native harness, smoke receipt, and settled original repository receipt. It
writes `worker-enrollment.json` in the existing private candidate directory
and prints its digest. If the owner used an alternate, its prior uncertain
execution and bounded alternate binding must still match. The interrupted
original is excluded rather than reset or credited.

Inspect the proposal and explicitly install the exact file as root:

```sh
sudo install -o root -g root -m 0644 <candidate-directory>/worker-enrollment.json /etc/ibis-native-jest.json
```

There is no automatic approval or installation. The worker revalidates this
root-owned, non-writable, non-symlink approval against the current FBM head,
pinned input blobs, harness, exact dependency identities and receipts. An
absent or invalid enrollment leaves backend-native observation disabled;
head or harness changes require a fresh owner qualification. No production
container, repository configuration, network-enabled test execution or package
installation is introduced by this lane.

The worker considers a deterministic frontier of at most 32 original backend
source/test pairs per enrolled head/image/harness, excluding owner qualification
and uncertain prior source/test paths (including closure overlap). After
queued/started work and observed failure leads, at most one fresh eligible
original test or durable settlement runs per cycle in the existing isolated
container. Unsupported mocks/host dependencies, excessive closures and
unqualified imports fail closed. The worker persists an execution intent
before invoking the runner, saves the independently validated receipt before a
fresh live-head check, and never repeats a receipt-less uncertain execution.
A saved receipt can be settled on a subsequent eligible cycle after cooldown.

New metrics are `backend_original_suite_attempts`, `backend_original_checks`,
`backend_original_checks_passed`, `backend_original_mismatches`, and
`backend_original_mismatch_prioritized`. A validated mismatch can only rank
an already eligible, exact-source audit; it is not a repair, queue admission,
red test, owner approval or proof of a complete backend suite. All ordinary
model-authored red/preserve checks, patch constraints, review, and admission
gates remain unchanged. Backend native regression controls on candidate patches
are separate future work. Passing these original tests does not increase
`verified_repairs`.

### BF: expand enrolled backend coverage and enforce native repair controls

The first 32-pair frontier produced 51/51 original test checks (10 test
files passed, 22 deferred) in the live owner-approved runtime. No original
suite mismatch and no verified repair was observed. Preserve the existing
state directory, sealed summaries, owner enrollment, harness, image, source
pin, runtime dependency allowlist and prior intent exclusions.

The frontier is now capped at 256 candidate pairs. The pinned FBM inventory
has 208 candidate pairs before the two owner probe exclusions. The existing
32 results are a prefix of this frontier, never re-executed; the scheduler
can continue into the remaining pairs. Each eligible cycle processes at most
four fresh candidates, with at most one actual original test invocation (or
one interrupted execution settlement). Only recognizable pre-execution
source-policy deferrals may be batched; unexpected errors, uncertain intents,
approval changes and runner outcomes stop the cycle. Logs distinguish
`backend_original_files_considered` and `backend_original_preflight_deferrals`
from original test check counts. Rejections now include bounded canonical
import specifiers when available. No additional dependency, mock, protected
path, integration service or host access is allowed.

When an ordinary single-source repair targets a backend module with a
settled original observation, bind the exact observed test pack, receipt,
summary, approved image, harness and enrollment digest to the frozen repair
plan as a `backend_original` native control. Prefer an observed mismatch over
a pass when both exist. The separately authorized candidate attempt must
pass the same case identities in the unchanged original test, with only the
single candidate source blob replaced. Revalidate evidence, scope, enrollment
and successful receipt before positive settlement. Changes to the original
test or other modules, deferred candidate execution, regressions, lost case
identities and uncertain attempts cannot satisfy the gate. A previously bound
plan is never rebound to new evidence.

This is an additional native regression gate, not a substitute for the
model-authored reproducible red/preserve baseline, owner admission, scoped
patch, independent runner or separate reviewer. No auto-deployment, FBM writes,
or production changes. No image rebuild or enrollment replacement is needed
for this upgrade because the approved runtime and harness are unchanged.
Old dependency-blocked results remain deferred, not repaired or reset.

### BF: owner-prepared, verified local backend source snapshot

Repeated per-blob GitHub requests can exhaust the public API quota even on
cycles that make no inference requests. The optional owner-only preparation
uses one bounded public archive download of the verified FBM `main` commit
after the existing shared cooldown has expired, then retains only the exact
backend source closure allowlist, related unit test paths, and pinned backend
runner input files. In the observed pinned inventory, the eligible backend
source/test selection is roughly 4.4 MiB before the three runner input files.

Run as the existing non-root IBIS operator, while the autonomous timer is
stopped and the shared worker lease is free:

```sh
python3 -B provision_source_snapshot.py --owner-prepare
```

Preparation uses the normal discovery/production/resource guards, exact live
head and complete tree verification and shared persisted GitHub cooldown.
It performs at most one credential-free HTTPS archive request to the fixed
FBM repository/commit (no redirect or alternative transport), with bounded
download and expanded archive quotas. It never extracts an archive member
to its supplied filesystem path, imports source code, installs dependencies
or runs tests. Selected regular members must match the corresponding pinned
tree's size and Git blob hash; missing, duplicate, linked or altered selected
members fail closed. The compressed archive is temporary. Only the bounded
verified object set and manifest are durably published, after a fresh live
head check. Exact existing snapshots are revalidated rather than downloaded
again. Interrupted preparation cannot publish a partial snapshot. A
two-directory retention bound requires owner review before further builds;
no cache deletion is automated.

At startup, the worker can open the private
`source-snapshots-v1/<head>-<tree>/` snapshot only for the exact current
pinned tree. Every requested object is independently size/hash checked on
read. Existing ordinary cache hits remain preferred; an available verified
snapshot object satisfies a cache miss locally. A missing object uses the
normal API path under the existing cooldown (not a second transport).
Corrupt objects cannot silently fall back to remote reads. The snapshot does
not expand source navigation, dependency/test scope, execution, admission,
publication or production authority. All live ref checks and cooldown honors
remain unchanged. Head changes require a new owner preparation; old
snapshots are never rebound.

Cycle metrics: `source_snapshot_active`, `source_snapshot_blob_hits`,
`source_api_blob_requests`. Measure actual request reduction on the Fedora
host before claiming a performance improvement. A large or incompatible
archive can be deferred safely; in that event the existing cache/normal API
workflow remains available.

### Owner-enrolled local-first Git source authority (BF)

This is the first local-first cutover, not an automatic import of production
files or a bidirectional sync. GitHub remains the existing default when the
fixed approval file is absent. Reconcile the current server development
checkouts, deployed image/source revisions and GitHub heads before enrollment;
never overwrite an uncommitted checkout, infer source from a compiled image, or
force-push a remote. Seed a **complete**, separate bare SHA-1 Git repository at
`/var/lib/ibis-local-source/free-black-market.git`, owned by root, readable by
the existing unprivileged worker, with a root-controlled parent, no symlinks,
hardlinks, external object stores, replacements, shallow/partial clone or
worker-write access. Reuse the current approved FBM head for this first
cutover; do not move it to an unqualified revision. Before activating, check
the exact repository commit/tree and run Git object integrity checks as the
owner. Inspect free space and preserve the existing resource floors. Remote
seeding/synchronization remains a separate explicit owner operation subject to
the existing source cooldown; never retry another transport to evade it.

With the worker drained and timer stopped, the owner installs
`/etc/ibis-local-source.json` as a root-owned regular file, mode 0644 or
stricter readable by the worker, with exact content:

    {"schema":1,"repository":"Blackmarket-coa/free-black-market","head":"<exact approved 40-hex local main commit>"}

From the reviewed worker checkout, as its existing unprivileged user, run:

    python3 -B -m development_agent.local_git_source --verify

This checks all selected backend paths from the qualified source-snapshot
selection against actual local Git objects; it prints the exact tree,
inventory count, verified backend paths and zero source API requests. It does
not create commits, modify refs, run application tests or grant publication.
Missing or invalid objects, approval/layout changes or a different local main
fail closed with **no** network fallback in enrolled mode. The approved head
does not advance automatically: the owner must reconcile and explicitly
approve each new local main, and existing head-bound runtime/tests must be
requalified as required. Do not auto-pull or auto-push; keep full Git history,
backup and recovery. No auto-merge or deploy.

The BF worker now reads its enrolled head, commit, tree and blobs from Git
without an HTTP source request. GitHub issue and CI data remain separate
read-only transports, with current-head binding and persisted cooldown.
A throttled CI poll cannot block unrelated local-only observations; no remote
cooldown bypass. Source navigation only considers already inspected local
objects when looking for cached callers. Existing source snapshot and public
source modes are retained for explicit owner recovery, not silent fallback.
Other discovery/provisioning tools and the reviewed draft publisher are not
changed in this stage. Separate qualification of local-authoritative changes,
reviewed fast-forward synchronization, additional repositories, and live
error-to-repair intake follows; the model cannot mutate this Git repository
or grant itself authority. Production files and running containers are not
the source authority. Inspect `source_authority`, `source_local_git_reads`
and `source_api_blob_requests` in completed BF summaries.

### Restricted private local source enrollment

A root-owned schema 2 approval is explicitly private. It has exactly the same
repository/head fields as schema 1, plus `public_head`, the owner-attested
already public commit. The full private head must contain that exact public
ancestor. The local reader verifies the ancestor's object identity and
calculates the recursive, NUL-separated changed path set with rename detection
disabled. Removed, renamed, added, modified and mode-changed paths are excluded
from the worker's regular-file inventory; direct blob access cannot retrieve
a changed-only object. Unchanged public bytes are still verified by Git object
identity and eligible under normal scope. Tree identity remains the actual
private head, not the public baseline. No private-path allowlist or private
content model access is introduced by this enrollment. Confidential new or
modified code is deferred pending separate scoped authorization/redaction.

In schema 2 cycles the worker never constructs a public GitHub metadata client,
skips remote CI poll and remote issue queue rows, and rejects attempts to resolve
remote issue metadata. Local planning and source audit keep current scope,
lease, review, and test gates. This does not establish a system-wide egress
firewall, publish/export approval or private discovery adapter. Other tools
and the independent discovery service still have their existing scopes.
Schema 1 enrollment remains compatible for the explicitly already-public
baseline. Never use schema 1 for unpublished history.

Owner must review and qualify private history and new head, keep the canonical
bare repo owner-controlled, and requalify any head-bound native enrollment
before use. Keep the existing private checkout separate from any public
publishing worktree; no private branch, tag, ancestry or artifact is eligible
for automatic publication. Publishable changes need independent approved
content/path and secret checks in a separately qualified export lane. The
worker remains review-only, no deployment, merge or GitHub writes.

### Owner-only private backend Jest requalification

Do not change the old runtime receipt's head or copy its passing test receipt
as evidence for another revision. For the first restricted private head,
an owner may prepare a separate root-controlled full bare candidate at
`/var/lib/ibis-local-source/private-candidate.git` and a schema 2 approval at
`/var/lib/ibis-local-source/private-candidate.json`. The active source remains
the already-public schema 1 baseline, its existing native approval remains
installed, and the worker must be drained. Invoke as the existing non-root
operator under the normal host and lease guards:
`python3 -B -m development_agent.private_jest --owner-prepare`.

The tool binds the prior public enrollment to the candidate's approved public
ancestor and filtered inventory; reads exact local dependency inputs, reconstructs
the complete previously approved lock projection, and requires byte-identical
projected inputs, versions, and exact prior passing source/test closure. It runs
the same unchanged original file freshly on the actual private revision under
the existing immutable network-disabled Jest/SWC harness and image. The previous
uncertain probe remains excluded. No dependency install or pull, GitHub transport,
inference, authority expansion, or automatic activation. Seal fresh intent before
execution, preserve mismatch/deferred/uncertain outcomes, and never repeat an
attempt under the same private head. This initial adapter does not rebind further
private generations or changed dependency inputs.

After a fresh passing result, the owner may review the private proposed
`worker-enrollment.json` under the worker state
`owner-private-jest-v1/<private-head>/`. Schema 2 retains the complete original
public candidate, public qualification and uncertainty record; its newly executed
receipt is bound to the exact private head and byte-identical selected closure.
The worker accepts this only for an explicitly enrolled schema 2 source with
matching public ancestor, validates both generations and their exact material,
and otherwise defers the backend lane. Root installation of the source and test
approvals is separate and must preserve the public rollback baseline. No changes
to deployment or export permissions; no full-suite or autonomous repair claim.

### Owner opt-in local application error indicators (unverified deployment provenance)

The autonomous BF worker can optionally observe bounded local Docker log
indicators when its owner-enrolled source authority is private-restricted.
This is a separate read-only observation lane, not discovery admission,
source attribution or repair. The root-owned, non-group/world-writable
`/etc/ibis-fbm-live-observe.json` approval must have exactly schema 1,
repository `Blackmarket-coa/free-black-market`, one Compose project name, and
a `containers` object mapping one to four of the fixed app roles
`backend`, `storefront`, `vendor-panel`, `admin-panel` to exact distinct approved
container names. It is disabled when absent; verify actual Compose labels
before the owner enrolls names. It cannot monitor a database, Redis, media,
encrypted messaging, or other service role.

Use only the local Unix Docker socket and a fixed narrow inspect template
(no environments, mounts, or full inspect records). Require exact running
container name, Compose project/service, immutable full container/image IDs,
start time and restart count. Read from the exact container ID with explicit
since/until epoch bounds for the last completed 15-minute window and tail
200; reject container starts within that window, changed identity, unavailable
or oversized reads. Recheck approval and source/host guard between
observations. Existing bounded log capture and fixed indicator patterns run
locally in memory; counts are lexical indicators, not unique incidents, a
complete sample, or confirmed defects. No raw logging or model access,
no arbitrary error text, no log hashes or private code/commit references.
Private state retains only exact container/image identities, fixed categories,
counts and sealed intent/summary. Journal summaries omit container/image
identity and raw strings. At most one attempt per window, uncertain intents
are not replayed; no backfill for missed windows or log replay after a failure.
No remote metadata, queue, repository, production or deployment actions
are authorized by this observer.

The live error observer always marks source provenance unverified. Neither a
mutable tag, live checkout HEAD, matching image ID in an unbound manifest, nor
a passed test proves the source built into a running image. Future releases
need trustworthy build-time source identity and image-to-source receipts,
including source/build-context integrity and owner-approved release provenance
before any exact revision-specific reproduction or admission. Observe without
guessing or retroactively claiming build provenance.

### Owner-only prospective application release context preparation

Current FBM app build topology supports four independent role contexts
`backend`, `storefront`, `vendor-panel`, `admin-panel`, each with the exact
tracked context-root `Dockerfile`. For a future **separately authorized**
local-only build, prepare the exact owner-enrolled private source context
instead of building an uncontrolled dirty checkout. Do not include external
directories or infer build arguments from a live container/environment.

Under the existing owner worker leases, paused timer/worker drain, private
local Git authority and host/resource checks, the non-root owner may invoke:

```sh
python3 -B -m development_agent.release_context --owner-prepare storefront
```

One or more distinct fixed application roles are accepted. The operation
requires an enrolled private commit and complete pinned tree. Each role
must be a real subtree with a regular tracked Dockerfile. Preflight every
selected subtree, including private committed differences within the role;
refuse symlinks/gitlinks, unsafe or duplicate paths, oversized input or other
unsupported file modes. Read only the root-controlled local Git object store,
with external protocols, lazy fetch, hooks and replacement objects disabled.
Create a private bounded Git tar of the subtree (384 MiB payload, 512 MiB tar,
20,000 rows, 180-second capture deadline). No extraction, Docker calls to build,
source execution, package download, or model. Independently check every tar
member against the exact source tree regular-file blob SHA, size, executable
bit and directory identity; reject omissions such as export-ignore, content
changes such as export-subst, duplicate/unexpected members, incomplete archives
or changed tar digest. Existing dirty/untracked files cannot enter the context.

A sealed intent, tar, and context receipt live in a distinct owner-private
`owner-release-context-v1/<private-head>/<role>/` directory under the benchmark
root, not scheduler/model data. Receipt pins repository, private head/tree,
context subtree, role, exact Dockerfile blob, archive digest/length, file and
payload counts, and private-path count. Only fixed role and counts reach the
owner journal; no private IDs or content. Do not upload, add to GitHub, export,
reuse as model input or send a context to a remote builder. This handling of
the complete committed subtree is exclusive to explicit owner preparation;
the BF private-excluded path restriction remains unchanged. Owner and worker
are the existing OS account, not a newly isolated security principal. Protect
these local artifacts accordingly. One preparation per head/role, including
uncertain/failed intents; preserve rather than silently retry or replace.

The context receipt alone does not establish what any current deployed image
contains. It explicitly does not authorize a build or deployment. Next
qualify the actual local-only image build producer, using those exact context
bytes as build input, pinned Dockerfile and an owner-approved classification of
build arguments/dependencies (particularly storefront); bind resulting
immutable image ID to the exact build/context/source receipt. Never capture
argument values or credentials in public evidence, retrofit source labels or
claim old image provenance. No build from this archive is authorized until
that separate producer and build scope are qualified. Ordinary worker cycle
does not invoke this tool, open its receipts or alter its evidence.

### Owner-only local Git draft commits

The local source authority remains read-only. Under the existing owner
worker leases and normal host guard, with the worker drained, prepare a
separate private, **bare** Git candidate repository:

```sh
python3 -B -m development_agent.local_candidate --owner-prepare
```

This seeds only the exact enrolled private main commit and ancestors into
`owner-local-candidate-v1/<private-head>/candidate.git`. It has no origin,
no configured network transport, no checkout, and no links or alternate
object store. Hooks, global Git config, lazy fetch, replacement objects,
and external protocols are disabled by the command. The exact base,
tree, complete object-store layout and private exclusions are rechecked.
An intent and receipt bind the isolated store. The seed uses a 2 GiB
source-object bound and an exact disk reserve above the existing 48 GiB
host floor. Existing live checkout, local authority and Github are
untouched. If an intent exists without a receipt, preserve it for owner
diagnosis rather than silently replacing or retrying it.

For a real single-file BF repair already **awaiting owner review**, inspect
the existing authenticated review and obtain the hash-bound preview:

```sh
python3 -B -m development_agent.local_candidate --owner-preview "$request"
```

After reviewing the actual artifact and approving that exact change, the
owner may supply the two preview digests:

```sh
python3 -B -m development_agent.local_candidate --owner-commit "$request" "$plan_sha256" "$artifact_sha256"
```

The command accepts only existing BF request IDs at the enrolled head,
unexcluded eligible regular source files, the sealed red and preservation
checks, positive candidate checks and reviewed author response, and the
matching verified owner DB outbox. It does not expand scope to new files,
private exclusions, dependencies, tests, protected source, qualifications,
or arbitrary patches. Existing BF settlement is still responsible for
native and repository preservation gates; this handoff rebinds the
positive test/review evidence rather than running a new full test suite.
An explicit hash-bound owner action is required.

Git plumbing uses a temporary index to construct one exact file change
from the private base commit. Independently compare the resulting commit
parent, tree difference, file mode, and blob bytes before creating a fresh
local `drafts/<request>` branch using a compare-and-create ref update.
Never update main or overwrite a draft. Private receipts retain the exact
commit/ref and approval bindings; normal journal output is sanitized.
A commit here is neither a new verified repair nor integration or release
approval. The draft's private ancestry must **never** be pushed or exported
to GitHub. A future promotion and public-only export need separate owner
review and exact scope gates.

The owner and worker still use the same OS account. No new OS-level
security principal was created; this is a separate repository and
controlled tool, not adversarial filesystem isolation. Neither the BF
scheduler nor model is given this repository or its private content, and
no ordinary worker cycle calls the owner-only commit tool.
