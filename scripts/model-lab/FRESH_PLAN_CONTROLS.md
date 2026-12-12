# CODER-95: fresh dependency-planner task, offline controls first

CODER-94 completed its known assisted cache repair on Fedora: receipt
`9094948098194b5440dc0a943240a12823c35acb0768517aee188150fff53365`, four real
requests, one accepted submission, no repairs, public/private pass, host-finalized receipt and
owned cleanup. Its reviewed source hash is
`cae632619ad1bddbc9f60571eac7bda0dac64fe413a831d9217d20a1cae90e17`.
The promise-returning loader contract passed; synchronous loader throws remain a disclosed
out-of-contract robustness limitation. Historical failures stay unchanged. PR 41 is merged.

## Different defect family

The fresh module is fresh-plan.mjs, exporting synchronous planTasks(tasks). Tasks contain IDs
and prerequisite arrays. The complete frozen contract is in fresh_plan_task.py: validate exact
JSON record shapes and bounded task/dependency counts; preserve arbitrary string identities;
reject duplicates, dangling references, self-dependencies and cycles; count repeated prerequisites
once. Return each ID once, choosing the earliest original input position among all currently
ready tasks at every step. Preserve all input, throw Error objects on invalid input, and produce
independent fresh arrays across calls. This is graph validation and deterministic topological
ordering, rather than cache invalidation, inventory concurrency or parser escaping.

Task freshness means new within this recorded lab sequence, not proof of absence from training
or a statistically representative repository benchmark. No general capability follows from one
finite task. The deliberately broken baseline simply returns input IDs.

## Independent offline controls before any model connection

Require the trusted reference to pass nine public groups and three separate independent groups.
The public host oracle uses indegrees and a priority heap, whereas the JS reference repeatedly
scans original records. The private oracle independently enumerates the first valid permutation
for all 64 directed graphs on three nodes, plus boundary/identity and error-recovery sequences.
Neither host oracle, test vectors nor reference is mounted into the candidate runtime.

Five deliberate mutations must fail both public and private suites, including their named
public check: lexical tie ordering, rejection of duplicate prerequisites, partial plans on cycles,
case folding, and input mutation. The baseline must fail both suites as well. Seven sources and
two fresh runtimes each yield fourteen actual executions (seven public, seven independent).
A malformed/missing runtime report is an infrastructure/verification failure, not a completed
negative control. The root must reject it rather than treating a crash as a correct rejection.

The trusted adapter captures observation intrinsics before candidate evaluation, restricts
imports/code generation, times synchronous module evaluation at 1000 ms and every complete call plus
observation/serialization at 500 ms, bounds source at 4000 UTF-8 bytes and protocol lines/results
at 20000 bytes, and emits fixed error categories without untrusted exception prose. The host
protocol also bounds initialization/operation waits at 30 seconds. Candidate
input values are created in the candidate realm from JSON. Input preservation and result-array
independence are observed even on rejection. A call timeout or primitive throw cannot satisfy
the required Error rejection. Docker is the security boundary; node:vm alone is not a sandbox.

Reuse the exact existing pinned Node image, --pull=never, network-none non-root read-only
containers, narrow source/runner mounts, 256 MiB memory, 128 MiB Node heap and one CPU per runtime.
Reuse approved SourceGate secret/version/permission checks, disk reserve, shared worker lock,
owned cleanup and final raw-source/profile/authority/evidence guards. Bind exact CODER-94,
its recomputed profile/history, accepted source, host-terminal receipt and public/private host
reports, preserving all old attempts and both pauses. New durable coder-95-once prevents repeat.

## Outcome and next step

CODER-95 is offline only. No --with-model mode, model-weight read, author/repair/reviewer call,
new candidate, engine load, download/install/build, paid API/CI request, owner/production service
change, ledger write or worker enablement. Existing image metadata inspection is read-only.
passed/component_qualified describe task-control qualification with cleanup and final guards;
model_qualified/candidate_qualified/automatic_coding_enabled remain false. Fixture sources are
not model results. Actual Fedora control qualification is pending.

After this component passes, separately bind its receipt and connect only this fixed task to
the native read/edit/test/host-terminal flow under a declared attempt budget. Preserve initial
attempt versus assisted repair outcomes, private acceptance, both pauses and the existing model
settings and limits. No actual fresh-task model trial is prepared or launched by CODER-95.

Local tests use actual Node and SourceGate controls with controlled scanner/container observations;
they cover oracle agreement, all intended mutations, bounded loops, async API rejection, input
mutation on errors, shared return arrays, exact prior receipt/artifacts, malformed reports,
private/cleanup/lineage failures and preserved markers. No local Next or Fedora result is claimed.
