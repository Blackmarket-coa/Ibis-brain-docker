# CODER-103: controlled native compiler feedback integration

CODER-102 passed its exact saved-source audit with receipt
`81a63a169d6c088324658195e0dd532e8f29f20400c9a9545b8ef1f6fe302bbc`
at `coder-tools/mobile-failure-audit.ly1n4gq9/manifest.json`.
The owner recorded six compiler runs/twelve parsed modules, six public replays and zero
independent executions/model requests, owned cleanup and no errors. All 79 Fedora mobile
preflight tests passed in 348.255 seconds.

The first saved bundle compiles but fails CLI validation and export wiring. The second
contains a duplicate `parseArgs` export in the helper and fails initialization. Both
original candidates and CODER-101 remain rejected. The audit is diagnosis, not acceptance.

## New integration

`qualify_mobile_compiler.py --base BASE` binds the exact successful audit, unchanged
source/profile and earlier CODER-101/100/99 lineage. It checks all six audit source bundles,
compiler JSON and raw public reports, including their exact hashes and intended failures.
The controlled integration starts from the exact rejected second bundle, not a repaired
checkpoint. It never starts a model or produces a model-generated repair.

`mobile_compiler_episode.py` adds a separate compiler-aware test tool and native episode.
The old bundle tool, task, compiler worker, public/private oracles, source gates, packet
builder, runtime images and single-file profiles remain byte-identical.

The registered `run_acceptance` action now does this for its exact current bundle:

1. Spend the snapshot's single test attempt and compile both approved modules.
2. Validate complete compiler evidence and exact source/bundle hashes.
3. Recheck authority before any behavioral execution.
4. On syntax failure, return `candidate_syntax_invalid`, fixed compiler categories and
   bounded duplicate-export identifier. Skip behavioral execution.
5. On syntax success, run the unchanged fixed public tests. Preserve CLI/wiring failures
   and distinguish later runtime failure. Compilation alone is never acceptance.
6. Recheck authority and cache the result defensively. Repeated requests return current
   cached truth without recompiling. A spent attempt with no valid cache cannot rerun.

The compiler remains parse-only: no linking, evaluation or candidate dependency imports.
Its diagnostics contain no raw exception/stack, guessed location, reference implementation
or proposed repair. A malformed/forged/stale compiler reply blocks rather than granting
behavioral work or extra attempts.

## Native workflow and controlled cases

Read/edit/test phases and exact current-ID schemas stay mandatory. Both complete file texts
must be submitted atomically, even for a helper-only repair. Existing two-submission,
one-repair and eight-native-call per-episode limits stay intact. Syntax-invalid submissions
consume an edit and test attempt; they do not gain a free repair.

The unchanged current-state request builder carries the newly executed compiler evidence
inside current public feedback. Source remains withheld until read; old source versions
and obsolete diagnostic results are not replayed. The native test description explains
compiler-only limits. No new model output budget or final model-summary request is introduced.

Two trusted controlled episodes use real isolated compiler/public/private checks:

- `one-fix`: initial rejected bundle fails compilation; a complete trusted reference
  submission compiles and passes public and independent checks.
- `helper-repair`: initial rejected bundle fails compilation; a complete trusted
  unknown-flag mutation compiles but fails CLI validation; one complete helper-only repair
  passes public and independent checks.

These use eight controlled turns, ten native calls and three submissions across two
separate episodes. Expected work totals five snapshots/five compiler runs/ten modules,
three behavioral executions and two independent fixture checks. Invalid syntax skips
behavioral work. Private cases never enter native histories/request packets, and repeated
private acceptance is denied.

Reference texts and synthetic native choices belong only to offline fixtures. They are
not generated repairs, evidence of author skill or a model trial. The host derives fixture
terminals from exact current cached executions; cleanup and final guards are required
before finalizing them. A failed integration leaves fixture terminals blocked.

## Isolation and next step

Use cached pinned Node, existing container mounts/resources and the qualified compiler
from CODER-102. No model engine, new weights/images, paid API, live native-project writes,
production/owner service change, worker connection or candidate/model promotion.
Both coding pauses, owner ledgers/services and all earlier markers remain. Use the shared
worker lock/new `coder-103-once` marker; never reset older markers.

Run the scoped `test_mobile*.py` preflight after `bind_audit(BASE)`. Local tests use real
Node compilation/oracles, trusted synthetic stand-ins for server artifacts and controlled
container/model observations. Actual Fedora integration remains pending. Fetch historical
Ibis object `14406d0ed9af7d6172e5ca335a77b02e3b3f905e` with the exact qualification pin
for unchanged legacy receipt binding.

Only after the integration receipt passes should a separate bounded actual model
continuation use this feedback. Keep that assisted result separate from the original
CODER-101 failure and any future fresh-task qualification.

Validation: all 23 new integration checks passed. A diagnostic rerun of all 102 scoped
mobile checks passed in 186.688 seconds without changing outcomes or runtime limits.
An earlier standard suite run failed one unchanged simulated-repair test; that case passed
in isolation. Observation during the rerun recorded one existing 100 ms VM timeout in a
parseBuild observation. The earlier failure's cause is not conclusively established. Keep
this timing sensitivity visible; no oracle or timeout is relaxed. The Fedora preflight
must pass before the offline integration starts. This is not a full unrelated-suite rerun
or an actual model result.
