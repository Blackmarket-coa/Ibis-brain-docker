# Local model lab: role-specific upgrades at zero incremental cash cost

Owner direction, December 9, 2026: improve models, tools and task workflows using existing
Fedora hardware. No paid APIs, subscriptions, rented compute, new hardware or promotional
credits. Existing hosting/electricity is owner supplied. Shared CPU, disk and time still
need measured budgets. No hosted CI minutes are requested by these changes: this directory
is outside the existing workflow's path filters. Run the tests locally/Fedora; do not imply
a skipped hosted workflow passed. The existing workflow, historical harness, pins, attempt
markers and evidence are unchanged.

## Current evidence and intended roles

Qwen3-Coder-30B-A3B-Instruct Q8_0 stays the baseline. CODER-64 authored one fresh
escaped-record solution that passed development and holdout checks. That is bounded author
evidence. CODER-66 produced five protocol-valid reviews with zero rubric passes; inspection
found three supported findings out of 21 and missed one seeded defect. It remains unqualified
as a reviewer. Hermes is mounted by the running `ibis-llama` owner service; do not remove,
stop or redirect it as part of this lab. No product worker or production service is enabled.

| Role | First candidate or software | Qualification required |
| --- | --- | --- |
| Coding author | Qwen3-Coder-Next, official Q4_K_M GGUF | Exact engine/template/tool compatibility, fresh scoped bug fixes, independent execution, held-out and repeated runs; compare against unchanged baseline |
| Independent reviewer | Nanbeige4.3-33B, artifact pending | Compatible CPU artifact, license/provenance, false positives on correct patches, supported findings on verified defects, missed bugs and explanation accuracy; separate fresh contexts |
| Optional fallback author/reviewer | Qwen3.8-27B, artifact pending | Evaluate only for an unresolved gap; no download-all policy or assumed general superiority |
| Owner assistant | Existing Hermes service | Preserve availability and source-grounded briefings; replace only after a separate assistant comparison and consumer migration plan |
| Navigation/retrieval | Existing qualified ripgrep, Serena, source-version and Gitleaks gates | Reuse receipts; verify each new model's actual native tool calls and current source authority |
| Editing | Qualified scoped Aider adapter | Reuse the immutable image and receipt; verify real edits and scope denials under the new model |
| Testing | Trusted runtime watchdog and repository-native checks | Tests run outside model authority; include correct controls, mutations, property/concurrency tests where relevant |
| Output validation | Existing structured schema and source-indexed review protocol | Enforce types, permitted tools/paths and citation provenance; valid JSON or real quotations do not prove correct reasoning |
| Later tuning | PEFT/LoRA and TRL, not installed by this stage | Verified training corpus, untouched evaluation split, compatible base and CPU training feasibility; no package installation before a useful trial is designed |

These models are challengers, not a benchmark ranking or promised drop-in replacement.
Do not use an unqualified reviewer to approve work autonomously. A reviewer should attempt
a minimal reproduction where feasible and cite the actual executed result separately from
its hypothesis. A model agreeing with another model is not independent behavioral evidence.

## CODER-67: acquire one candidate, without running it

Official source: <https://huggingface.co/Qwen/Qwen3-Coder-Next-GGUF>.
Publisher license declaration: Apache-2.0. Revision
`b82fb7382639d97b38fa7672e526c760c2fb358e` is immutable in all four download URLs.
The exact API-reported sizes and LFS SHA-256 values are embedded in
`acquire_coder_next.py`. Source metadata endpoint:
<https://huggingface.co/api/models/Qwen/Qwen3-Coder-Next-GGUF/tree/b82fb7382639d97b38fa7672e526c760c2fb358e/Qwen3-Coder-Next-Q4_K_M>.

Four shards total **48,410,992,032 bytes (45.086 GiB)**. The owner's inventory reported
95.9 GiB free: projected free space is about 50.8 GiB. The script requires the remaining
download bytes plus **40 GiB reserve and 6 GiB working headroom** on the actual destination
filesystem. Q5_K_M totals 52.816 GiB and does not fit that combined budget at the observed
free space. Q4 is a storage-compatible evaluation choice, not evidence of equal accuracy
to Q8/F16. Never combine untested quantization and a new engine into an unexplained result.

Run the offline lab tests before acquisition (15 acquisition checks; later stages add their own checks):

```bash
python3 -B -m unittest discover -s scripts/model-lab -p 'test_*.py' -v
python3 -B -u scripts/model-lab/acquire_coder_next.py --base "$HOME/llm-benchmark.r4fQz399"
```

Use a bounded user systemd service for the second command so laptop disconnection does
not kill it. Acquire at most one model; no Docker image build/pull, package installation,
service API call, production checkout change or inference request is performed. The script
requires both pause flags throughout, uses the existing worker lock, preserves Hermes and
baseline files, and creates only a dedicated model directory, lock if missing and attempt
evidence. Interrupted bytes remain `.part`; a later explicit invocation can resume using a
validated exact range. All bytes, including the prior prefix, must pass the complete SHA-256
before publication. A server ignoring Range, wrong length, bad digest, symlink/hardlink,
existing conflicting final file or disk/pause failure stops without deleting source files.
Conflicting final+partial files stop for inspection, including an interrupted publication.
Signed CDN URLs and raw exception messages are not saved. No automatic network retries.

`manifest.json` distinguishes acquisition success from model quality: `models_evaluated`
and `model_qualified` remain false. A partial acquisition is not a qualified artifact set.
After success, verify a pinned compatible CPU engine and split-GGUF load in isolation.
The historical engine's compatibility has not been established for this candidate; do not
redirect the owner service or invoke the automatic worker with these files.

## Shape behavior before considering weight training

1. Register each role's task contract and acceptance criteria before generation. Preserve
   historical failures and spent budgets; known review mutations are development data now.
2. Establish engine/template/context correctness, then test model-appropriate sampler and
   output budget. Change one attributable factor at a time. Keep the existing 16-core
   allocation and one active generation; measure prompt processing, generation and total time.
3. Supply the smallest sufficient approved source context, actual tool evidence and a few
   independently verified examples. Model output must not become a new source of authority.
4. Build a versioned example ledger: source revision/hash, requirement, candidate patch,
   asserted defect, independently reproduced outcome, corrected explanation and adjudicator.
   Include clean patches and rejected false claims, not only bugs. Exclude real private
   communications, secrets and encrypted user content; use approved code/synthetic fixtures.
5. Split by task/project or defect family to reduce leakage. Freeze an evaluation set before
   prompt or adapter tuning. Never recycle held-out answers as training while reporting the
   same set as unseen. Generated examples need external verification, not model self-labeling.
6. Try prompt/examples before LoRA. A later adapter trial starts with a small supported model
   to learn the workflow, uses only validated examples and measures regressions against the
   unchanged base. Large-model CPU training time/storage must be measured first; spare RAM
   does not establish feasibility. Preserve the base; an adapter is separately versioned and
   removable. Q8 GGUF inference weights are not assumed to be the training checkpoint.

No automatic self-training, weight modification, broad coder/reviewer qualification or
production deployment is introduced here. Keep CK-15/16/19 and both pause gates open.

Training references: <https://huggingface.co/docs/peft/main/en/conceptual_guides/lora>,
<https://huggingface.co/docs/trl/main/en/sft_trainer>.

## CODER-68 compatibility passed; subsequent coding evidence

The owner has supplied a successful four-shard acquisition receipt and 50.76 GiB remaining
free disk. See [COMPATIBILITY.md](COMPATIBILITY.md) for the separately budgeted existing-engine
load and one constrained chat smoke. It performs no model/image download and does not
replace the running owner assistant. Do not run the acquisition command again for this stage.

The owner subsequently supplied a successful CODER-68 receipt with verified cleanup and
one 10-token constrained reply. See [CODING_EVALUATION.md](CODING_EVALUATION.md) for the
prepared CODER-69 known-task attempt using the same qualified Aider component. The current
combined lab suite had 38 tests at preparation. CODER-69 subsequently failed at 6/10 on Fedora;
its complete saved response confirms the model omitted the key fix and retained the inventory
race, with normal untruncated output and successful application of its two declared edits.
Compatibility success does not qualify coding, reviewing, tool navigation or broad operation.

See [STRUCTURED_EVALUATION.md](STRUCTURED_EVALUATION.md) for separately budgeted CODER-70:
one publisher-sampled whole-file JSON response, no Aider changes or repair feedback. The current
lab suite has 48 tests. Both sampler and author interface change, so its eventual result belongs
to the joint configuration, not a sampler-only claim. CODER-70 did not reach generation, as recorded below.

CODER-70 subsequently stopped before generation: its single-line serialized prompt violated the
unchanged source reader's line budget. The owner confirmed models_evaluated=false, cleanup=true
and no response. See [CONTEXT_RELEASE.md](CONTEXT_RELEASE.md) for the reproduced integration
failure and CODER-71 correction. The original request bytes/settings are retained; complete
messages and original source are scanned before transport serialization. Current lab suite:
56 tests at preparation. CODER-71 subsequently reached generation and failed the same four
development groups (6/10 passed), with normal output and verified cleanup. Its source still
uses colliding keys and updates stock after suspension. Neither candidate held checks nor the
expanded candidate audit ran. Preserve that failure and its spent marker.

See [FEEDBACK_REPAIR.md](FEEDBACK_REPAIR.md) for CODER-72: a separately budgeted continuation
from the exact saved candidate, at most two repairs using executed development feedback.
Reproduce the saved failure and reuse bound controls; withhold the separate sequence and
expanded audit from feedback. The combined lab suite now has 73 tests. Fedora CODER-72 is
pending. Any pass is assisted known-task development awaiting maintainer review, with no
first-attempt/unseen-task/broad qualification claim, worker enablement or production change.

## CODER-72 result and CODER-73 offline diagnosis

CODER-72 completed on Fedora: both feedback repairs reached 9/10, first failing conservation,
then rollback_interleaving. Cleanup and guards passed; the two-repair budget is spent. The
second repair claims before suspension but resets old stock on failure, which can undo another
success. Both candidates use a NUL separator that still collides when inputs contain NUL.
The old fixed keys pass does not establish identity correctness. No held sequence or expanded
candidate audit ran. Preserve all scores and markers.

See [SAVED_REPAIR_AUDIT.md](SAVED_REPAIR_AUDIT.md) for CODER-73's no-inference audit: bind saved
bytes, replay both development failures and run a targeted NUL collision probe with the trusted
reference control. 84 local lab tests pass, including actual Node controls for the two defect
mechanisms. Fedora audit pending; no new repair, model call, worker enablement or production
change. Diagnostic success means candidate defects were reproduced, not that candidates passed.

CODER-73 subsequently completed on Fedora. The owner supplied the exact receipt and cleanup
flags recorded in [SAVED_REPAIR_AUDIT.md](SAVED_REPAIR_AUDIT.md): the reference passes, both
saved failures reproduce, and both candidate NUL keys collide. The no-inference audit is now
closed; both candidates and broad coding remain unqualified. PR 26 is merged.

The next preparation is a fresh-task comparison of unchanged prompting versus the
[human-authored reasoning guide](CODING_REASONING_GUIDE.md). The guide is not yet connected to
model requests, and no trial is implemented or launched by this documentation update. Freeze
independent task controls and a two-candidate pilot budget before generation; related tasks
measure transfer within a disclosed defect family. Preserve all spent budgets, both pauses
and the requirement for later fresh/repeated repository evaluations.

## CODER-74 prepared: baseline versus guided fresh cache

[FRESH_CACHE_COMPARISON.md](FRESH_CACHE_COMPARISON.md) supersedes the earlier pending-preparation
statement above. `compare_fresh_cache.py` defines a new one-file asynchronous cache task with
explicit runtime capabilities and eight independent acceptance groups. Require the trusted
reference to pass and the baseline/four deliberately broken mutations to fail before model
loading. Generate one baseline and one guided response in separate contexts, before grading
either; no repair, reviewer, seed sweep, new dependency, model/image download or production
change. The guide's middle sections are now explicitly connected to the guided arm only.
The same Next engine/weights/sampler/context/output budget are retained. This is a two-arm
related-family transfer pilot, not unseen-family or broad qualification.

All 103 local lab tests passed (19 new), including actual Node reference/baseline/mutation,
loop-deadline and import-rejection controls, actual source-gate releases, exact packet/receipt
binding, transport bounds, grading order, spent markers and cleanup/final guards. No hosted CI
result is claimed. Fedora execution and model-quality outcomes are pending. Keep both pauses
and CK-15/16/19 open; a guided task pass still requires maintainer review and fresh/repeated
repository acceptance before promotion.

## CODER-74 failed; CODER-75 native navigation prepared

The owner supplied the complete CODER-74 receipt: baseline 7/8 versus guided 4/8, normal bounded
outputs, verified sampler, no runtime error and successful cleanup. Both retained colon-colliding
keys; the guided version also broke invalidation/generation ownership. The guide is **not
adopted as the default**. It remains disclosed development material, and the spent two-arm
comparison is preserved. More context did not improve this pilot; do not generalize one run
into a universal claim about prompts or models.

See [NEXT_NATIVE_NAVIGATION.md](NEXT_NATIVE_NAVIGATION.md) for the exact result and CODER-75:
four existing synthetic source-gated read-only cases under the new Next model. Reuse Serena,
real secret/version checks and actual native-evidence validators; require Next's own native
calls rather than inheriting the old Qwen qualification. No editing/execution tool, model
review, repairs, new packages/downloads or production changes. At most six protocol rounds
per case, 768 tokens per request, under the existing overall session budget. A pass concerns
navigation/search only; broad coding remains unqualified.

All 115 local lab tests passed (12 new native-navigation checks). The new tests use controlled
model/Serena responses with the actual native tool parser and independent answer/source-history
validators; they do not claim a real Next/Serena qualification. Fedora CODER-75 is pending.
Both coding pauses and CK-15/16/19 remain open.

## CODER-75 framing failure; combined CODER-76/77 prepared

The owner supplied three genuine native calls and the correct inner JSON for the first Python
case. CODER-75 rejected its Markdown json fence with JSONDecodeError; cleanup passed and later
cases did not run. Preserve that raw-format failure. It does not establish a failure of the
captured native calls or body/caller reasoning.

[NAVIGATION_FRAMING.md](NAVIGATION_FRAMING.md) defines a narrow explicit decoder: plain JSON or
one complete json fence, without prose, extra data, duplicate fields or invented values. Keep
the unchanged schema, truth and native/search-evidence validators. The combined
`qualify_framed_navigation.py` runs the exact saved-byte CODER-76 audit before loading a model,
then all four known cases under the corrected CODER-77 profile. Requests/settings/tools/scope
are unchanged; report raw format compliance separately. New coder-77-once preserves the old
failure/budget. No separate offline service or receipt-copy step is necessary.

All 129 local lab tests passed (14 new), with controlled replies and actual evidence validators;
no actual server result or hosted CI result is claimed. Fedora execution is pending. No new
download, guide adoption, editing/execution tool, worker enablement or production change.
Both coding pauses and CK-15/16/19 remain open.

## CODER-77 verified; combined CODER-78/79 test tool prepared

The owner supplied the final CODER-77 receipt: all four native cases passed, 11 real model
requests/responses, verified cleanup, no errors. Three finals were fenced under the explicit
profile, and raw-JSON-only compliance remains false. This qualifies known read-only native
navigation/search, while broad coding remains unqualified. PR 30 is merged.

[FIXED_TEST_EXECUTION.md](FIXED_TEST_EXECUTION.md) introduces run_acceptance(snapshot_id),
restricted to one registered, version/secret-checked fixed development profile. The model
cannot supply commands, paths, filters, source or success values. Real offline controls must
pass before optional native Next cases for pass, behavioral failure and runtime failure.
Each native case uses a fresh snapshot and must trigger real execution. Repeated calls can
reuse only current valid receipts; source/authority/profile changes invalidate them.

All 148 local lab tests passed (19 new), including actual Node and SourceGate controls and
native protocol fixtures. Fedora qualification is pending. No downloads, new dependency,
editing tool, guide adoption, worker enablement or production change. Both pauses and
CK-15/16/19 remain open. One bounded --with-model invocation combines both qualification steps.

## CODER-79 verified; combined CODER-80/81 coding episode prepared

The owner supplied the exact qualified test-tool receipt: component/native cases passed,
10 real test executions, six model requests, one fresh execution per pass/failure/runtime
case, verified cleanup and no errors. Known navigation and the one fixed development-test
profile are now qualified for Next; code repair and broader operation remain unqualified.
PR 31 is merged.

[NATIVE_CODING_EPISODE.md](NATIVE_CODING_EPISODE.md) prepares the first integrated native
read/test/submit/test/optional-repair exercise. Start from the exact saved CODER-74 7/8 baseline
candidate and reproduce its identity failure before loading Next. One file, immutable versions,
strict current-parent checks, maximum two complete submissions, one repair, eight model
requests and independent final checks withheld from feedback. No declined guide/reference
solution enters model context. A pass is assisted known-task work awaiting maintainer review,
not a fresh-task or broad qualification claim. Both pauses and CK-15/16/19 remain open.

Local validation: all 165 model-lab tests passed, including 17 new episode checks.
Controlled replies exercise the gateway; actual Fedora/Next repair remains pending.

## CODER-81 failed; CODER-82 offline diagnostics prepared

The submitted nested-map candidate had a duplicate lexical declaration; its attempted repair
was byte-identical and correctly rejected. Preserve the failed receipt, first syntax failure,
spent marker and both pauses. Independent final candidate checks were never reached.

[EPISODE_DIAGNOSTICS.md](EPISODE_DIAGNOSTICS.md) bundles parse-only syntax category/location,
source binding, trusted runtime-category mappings, explicit unchanged-source rejection and
accurate first-failure phase/turn/submission records. The offline runner binds saved CODER-81
bytes and checks six parser cases without evaluating source or loading a model. Helpers await
separate integration; all old profile/code hashes and model budgets remain unchanged.

All 177 local model-lab tests passed, including 12 new diagnostic tests. Actual Node
parsing of the attached saved candidate returned duplicate_binding at line 64 with the
original source hash. No model call or candidate repair occurred. Fedora remains pending.

## CODER-82 verified; controlled native diagnostic integration prepared

Exact receipt 7bd5a38ea4359095aad5c9b084cc107743470f784d32d0eb12a2abf8c5a60745:
six parser controls, no inference, cleanup true, no errors. Saved syntax failure at line 64
and explicit unchanged-source rejection were verified. PR 33 is merged.

[NATIVE_DIAGNOSTIC_INTEGRATION.md](NATIVE_DIAGNOSTIC_INTEGRATION.md) prepares CODER-83:
compose source-bound syntax feedback with fixed tests and the immutable native episode under
a new profile. Six controlled native turns reproduce a syntax failure, then submit a trusted
reference fixture and test/report its current result. Three parse invocations, two behavioral
executions and separate final acceptance, plus cached/stale/no-op/final-truth denials. Zero
model requests; this cannot be scored as a model repair or qualify the coding model. Both
pauses and all earlier budgets remain intact. Actual Fedora integration remains pending.

All 192 local model-lab tests passed (15 new integration tests), including actual Node
syntax/behavior/private verification and controlled native dispatch. Local scanner/container
observations are fixtures, not actual Fedora or model outcomes.

## CODER-83 verified; actual CODER-84 diagnostic continuation prepared

Receipt e98e4564bda742bb4d9a812433a2c08b795c322ff8b7012f07a91f6f80eb160e
verified six controlled native turns, three parses, two behavioral executions, zero model
requests, independent control pass and owned cleanup. Exact combined profile:
c70efd4376d9dea2af27d4860be0b60a1753d18476814452c3452f3f30a99f83.
PR 34 is merged; its fixture reference is not a model repair.

[MODEL_DIAGNOSTIC_CONTINUATION.md](MODEL_DIAGNOSTIC_CONTINUATION.md) prepares an actual
bounded Next attempt using that unchanged integration and the exact saved CODER-81 syntax-invalid
source. Native read/test, at most two complete submissions/one repair, maximum eight requests,
then independent final checks without further feedback. No reference/guidance enters model
context. Same model/images/sampler/context/cores/permissions and existing guards; new coder-84-once
preserves every historical budget. Actual Fedora/model outcome pending; both pauses remain.

All 204 local model-lab tests passed (12 new live-wrapper checks). Controlled HTTP/model
replies and host reports are fixtures; real Node parsing verifies syntax feedback. No local
Next inference or Fedora repair result is claimed. Other qualified code/pins remain unchanged.

## CODER-84 premature final failed; CODER-85/86 required-tool policy prepared

Exact failed receipt 58ed1af31f85ad6337be5d4d2b23e7d08f5630c6f7a3bb20fc9664dccb4828a9:
Next received the line-64 diagnostic, then returned a correct failure summary instead of
submitting a repair. Zero edits/behavioral executions; completion guard correctly rejected it.
Three actual model requests, one parser invocation, cleanup true. PR 35 is merged.

[REQUIRED_NATIVE_PHASES.md](REQUIRED_NATIVE_PHASES.md) prepares exact saved-response replay
and mandatory API tool selection, then optional actual bounded configuration trial. Initial
read/test requires a native call; single-action phases force that approved function; terminal
phase has no tools. Host rejection still applies, with no synthesized calls, fallback or extra
budget. Engine enforcement remains unverified until the actual run. --with-model combines
CODER-85 controls and CODER-86 trial; same source/prompt/model/sampler/tools/tests/guards and
both pauses. Preserve every earlier score/marker. Actual Fedora/model outcome pending.

All 216 local model-lab tests passed (12 new required-policy checks). Real Node parsing
and controlled transport/host fixtures verify phase requests, early-final rejection, no retry,
exact historical evidence, offline/actual root requirements and preserved markers. Actual
pinned-engine enforcement and model repair remain pending.

## CODER-86 wrong ID rejected; CODER-87/88 exact-target schemas prepared

Exact failed receipt 045298ca08a3a506f55311a4cb77f679255da01cd644c6a1efebc45c7cd12f74:
required tool choice produced read_source, but Next changed one character of the assigned
snapshot ID. The host correctly rejected it before source release, parsing or edits. One
actual request/response, cleanup true. PR 36 is merged; all earlier failures remain preserved.

[SNAPSHOT_BOUND_NATIVE_PHASES.md](SNAPSHOT_BOUND_NATIVE_PHASES.md) constrains read/test IDs
and edit parent IDs to singleton current-ID enums, refreshed after immutable edits. No model
argument rewriting or relaxed host check. --with-model combines CODER-87 saved-byte/schema
controls with one bounded CODER-88 actual trial. All other source/prompt/model/tool/test/budget
settings stay the same. Engine enum enforcement and actual repair remain pending. Both pauses
and broad qualification remain open; no downloads, installations or production changes.

All 227 local model-lab tests passed (11 new snapshot-binding checks). Controlled transport
with real Node parsing verifies exact IDs across immutable edits, unchanged schemas, strict
wrong-ID rejection without retry/release, exact failed evidence, offline/actual root requirements
and preserved markers. Actual Fedora/engine enum enforcement and model repair remain pending.

## CODER-88 syntax failures recorded; CODER-89 richer evidence prepared offline

Receipt b29c269762ba759abb9bccb0599a8c93ed6951e3e2413cad91f2ab0d7d9d7c77:
seven real requests, two accepted syntax-invalid versions, three parses/zero behavioral runs,
truncated final response, cleanup true. Native version phases progressed, but no task/model
qualification passed. The final applied source still duplicates pendingsMap; final model prose
about innerPromise is not parser evidence. PR 37 is merged. All spent budgets stay preserved.

[SYNTAX_EVIDENCE.md](SYNTAX_EVIDENCE.md) prepares CODER-89: new parse-only identifier/line
feedback plus at most five exact approved source lines, explicit long-line omissions, strict
schema/source/hash binding and bounded output. Bind both actual accepted sources and replay
six parser cases with existing pinned Node restrictions. No source edits, behavior tests, model
call, live-profile replacement, package/download or production change. Both pauses remain.

All 239 local model-lab tests passed (12 new evidence checks). Actual Node parsing verified
identifier/source-window accuracy, no execution, malformed/forged metadata rejection and honest
omissions. Controlled source/scanner/container fixtures verify full offline flow, historical
application binding, cleanup invalidation and marker preservation. Fedora remains pending.

## CODER-89 verified; combined native evidence integration/trial prepared

Exact receipt f642c6812f04e3c8985caf004aa0279fc73ad7c1540103b810e70c13da6b9fd3
verified six offline parser controls, pendingsMap in all three saved versions at 64/64/65,
exact source context, no model call and owned cleanup. PR 38 is merged; CODER-88 stays failed.

[NATIVE_EVIDENCE_EPISODE.md](NATIVE_EVIDENCE_EPISODE.md) prepares CODER-90 controlled native
feedback integration and optional CODER-91 actual trial. Preserve the qualified parser/evidence
validator, current-ID schemas, required tools, model transport/prompt/settings/tests/budgets.
Validate richer replies against exact approved bytes; separate controlled and actual execution
counts and require a fresh actual snapshot. --with-model combines controls and the bounded trial
without an extra offline job. No reference/guide/private results enter actual context. Both
pauses remain; actual Fedora/model result pending and broad qualification stays open.

All 254 local model-lab tests passed (15 new integration checks), including actual Node
parser/behavior/private controls and controlled transport. Rich context reconstruction, cache
isolation, source revocation, separate fresh-model counts, failure-before-model, missing usage,
private failure, cleanup and exact evidence binding are covered. No actual Next outcome claimed.

## CODER-91 candidate passed public tests; final reporting failed; offline audit prepared

Receipt 0b2b945c6a569ea4cd08f0f7944920aaafd8a3584d5089e2e1a9dee378fefc06:
one actual submitted fix passed all eight groups, then non-native tool markup failed strict
final JSON decoding. Independent candidate checks were not reached. Five actual requests,
cleanup true. Keep the historical failure and marker unchanged. PR 39 is merged.

[SAVED_EVIDENCE_CANDIDATE_AUDIT.md](SAVED_EVIDENCE_CANDIDATE_AUDIT.md) prepares CODER-92:
bind exact native/applied source/public host evidence and failed final response; scan and
retest unchanged source with public and independent checks plus reference/mutation controls.
No new model call/source edit. Audit completion and candidate check results are distinct;
no retrospective task pass or broad qualification. Both pauses remain set.

All 263 local model-lab tests passed (9 new saved-candidate checks). Native/applied source,
public host evidence and final JSON rejection are bound; actual Node oracles verify controls
and candidate results, with diagnostic/private-failure semantics, cleanup/guard invalidation
and markers. Exact-hash local reconstruction passed public 8/8 and independent 3/3; Fedora
audit remains pending and CODER-91 is not retroactively accepted.

## CODER-93/94: host terminal receipts after verified CODER-92

Fedora CODER-92 passed, exact receipt
`974ab1036e0f425e410a4c218453b86b40075f251a209c8ce0b804f84a5a3f7b`:
unchanged saved source passed public 8/8 and independent 3/3, no model calls, clean teardown.
CODER-91's failed final reporting remains failed. This supersedes the pending audit status above.

[HOST_TERMINAL_EPISODE.md](HOST_TERMINAL_EPISODE.md) declares a new completion policy:
require native read/edit/current tests, derive terminal truth from cached host execution, then
independent checks and final guards. No redundant model-final JSON echo or text-tool execution.
Optional --with-model runs offline controls first, then a separate bounded actual episode from
the original invalid source with unchanged model/tool/test budgets. No broad qualification,
production/owner-service change, download or worker enablement; both pauses remain required.

Validation: all 287 local model-lab tests passed, including 24 new terminal-receipt tests.
Real Node oracles run locally with controlled scanner/container/model observations; no actual
Next outcome is claimed. Fedora controls and the separately budgeted model trial are pending.

## CODER-94 verified; CODER-95 fresh graph-task controls prepared

Exact Fedora receipt `9094948098194b5440dc0a943240a12823c35acb0768517aee188150fff53365`
records the complete known assisted repair: four model requests/responses, one submission,
zero repairs, public/independent pass, host finalization without model echo and clean teardown.
PR 41 is merged. This supersedes the pending CODER-94 statement above. Exact source and diff
review passed for the promise-returning-loader contract; synchronous throws remain outside it.

[FRESH_PLAN_CONTROLS.md](FRESH_PLAN_CONTROLS.md) prepares CODER-95: a new dependency-planning
family with explicit validation, stable topological ordering, cycles, input preservation and
fresh results. Freeze independent heap/permutation oracles before any inference. Require
reference success, baseline failure and five intended mutations to fail both public/private
suites across fourteen real runtimes. Offline only; no model trial or worker connection yet.
Both pauses and broad qualification stay open. Existing source/profile/image pins remain intact.

Validation: all 309 local model-lab tests passed (22 new planner checks), including actual
Node public/private controls and independent host-oracle agreement. Fresh frozen arrays are
accepted, while shared mutable results, primitive throws, asynchronous APIs and bounded loops
cannot pass the declared contract. Scanner/container observations are controlled fixtures;
Fedora task-control qualification and actual fresh-task model performance remain pending.

## CODER-95 verified; CODER-96 fresh native model trial prepared

Fedora receipt `81e490e52e5d1144c5688820fb8d7725a2e410454cd4c6a2a4a500695c7033aa`
verified all seven public/seven independent task controls, clean teardown, zero inference and
no errors. PR 42 is merged. This supersedes the pending CODER-95 statement above.

[FRESH_PLAN_NATIVE.md](FRESH_PLAN_NATIVE.md) prepares the actual model trial: explicit
fresh-plan.mjs source/test profile, qualified parse-only evidence and fixed native phases,
controlled one-edit/syntax-repair integration before engine loading, then one fresh-context
Next episode from the unchanged broken baseline. Same model/settings/limits, maximum two
submissions/one repair/eight requests, private final checks and host-derived terminal status.
Separate first-submission success from repaired success and fixture from actual executions.
No old profile/oracle/scope changes, guide/private/reference leakage, final model echo,
production/owner-service change or worker enablement. Both pauses remain required.

Validation: all 335 local model-lab tests passed (26 new planner-native checks). Actual Node
oracles/parser and SourceGate controls combine with controlled scanner/container/model
transport fixtures. Exact scope, cached/source-bound truth, syntax versus behavior, no final
echo, first-submission versus repaired success, private exclusion, fourteen-report binding,
revocation/secret/stale/no-op denials, usage/cleanup/final-guard failures and preserved markers
are covered. Actual Fedora/Next fresh-task performance remains pending.

## CODER-96 reviewed; real repository task controls prepared

Fedora CODER-96 receipt `328b667a8fb3e9aec4582e488ccbdf837ea72313f75a1aeea3cc4c599811145b`
verified the fresh planner on its first submission: four model requests, no repair, public/private
pass, host finalization and clean teardown. Exact source/diff review and local replay also passed.
PR 43 is merged; this supersedes its pending result above. Broad coding remains unqualified.

[REPOSITORY_UPDATE_CONTROLS.md](REPOSITORY_UPDATE_CONTROLS.md) prepares CODER-97: an actual
pinned repository defect in scripts/update_all.sh (failed build can be followed by up, caller-cwd
selection and committed CRLF). Qualify independent control matrices in a disposable Bash fixture
with fake Docker only, no daemon socket/real project/services. Require reference success, original,
explicit LF-only diagnostic and five intended mutation failures across sixteen public/private
runtimes. Verify exact Git commit/blob/working source and preserve all original bytes and both
pauses. No model trial, actual Compose operation or repository repair is launched by this step.

Validation: all 354 local model-lab tests passed (19 new repository-task checks). Actual
Node/Bash/SourceGate controls reproduce the original and LF-only failure, discriminate all
sixteen public/private runs, accept equivalent explicit exit checks, preserve exit/cwd/argv,
and reject project permission writes, hangs and broken observation frames. Git source/blob/
symlink checks, exact prior accepted-source/host evidence, offline/no-model status semantics,
private/cleanup/final-lineage failures and attempt markers are covered. Scanner/container/host
observations in flow tests are fixtures; Fedora control qualification remains pending.

## CODER-97 Fedora preflight stopped; fixture launcher corrected

The supplied Fedora log ends with five of 354 host-preflight tests failing before shell-worker
readiness, with no service launch shown. Tests had invoked the guarded Bash adapter directly
on the Docker host. A controlled visible-socket reproduction exits 2 before ready, matching
the failure shape; actual socket visibility was not printed by that log. Keep the failure and
all worker/task/oracle/pin guards intact. This is not a model or actual Compose failure.

The fixture launcher now uses the existing pinned isolated Node container whenever Docker is
available, refuses a visible socket without isolation, and has no fallback after Docker failure.
The no-Docker/no-socket local branch is for trusted unit controls only. All tests stay required;
resource limits, narrow read-only mounts and exact-name/owner-label cleanup are checked.
The CODER-97 production runner, task source and verification profile remain byte-identical.
Fedora retry is conditional on its attempt marker being absent; no marker reset is authorized.

Correction validation: all 360 local model-lab tests passed (six new fixture-runtime checks).
Actual local execution used trusted no-Docker/no-socket Node/Bash fixtures; Docker selection,
mount/resource flags and owned cleanup are controlled checks. The unchanged worker's socket
refusal was reproduced before readiness. Actual Fedora container execution and CODER-97
qualification remain pending; no safety guard/oracle/qualification profile was relaxed.

## Confirmed Bash capability correction

The second Fedora preflight ran 360 tests and stopped with five Docker fixture startup errors
(exit 2, empty bounded stderr); it did not launch CODER-97. A separate isolated probe confirmed
that the historical Node 24 Alpine image has no /bin/bash or /usr/bin/bash and no visible Docker
sockets. Missing Bash explains the isolated startup failure. The earlier host-socket explanation
was a hypothesis, not a verified Fedora finding; retain both failed logs without changing them.

The cached image sha256:873f586f3794f52281bd039bf02c048a0be08fde619338f9941bad1eb6b34530
was probed on Fedora: Node v24.22.3, x64, /bin/bash available, Bash 5.2.15(1)-release exits 0,
and neither Docker socket visible. repo_update_runtime.py pins this task-specific image by
content ID and rejects a different ID, non-linux OS or non-amd64 architecture before creating
the attempt marker. Fixtures and actual shell controls override the entrypoint to Node.
The new runtime module is included in the qualification source/profile fingerprint and the
receipt records shell_runtime_image. Historical Node/model/planner profiles remain unchanged;
update-worker.mjs, socket guard, original script bytes, task contract and oracles are unchanged.
No image pull/build or model call is added. Run all required tests on Fedora before launching
CODER-97, only if coder-97-once is absent. Never delete/reset it. Both pauses stay set.

Validation: the full 361-test local model-lab suite passed; after the final receipt-field and
pre-marker regression additions, all 27 targeted repository-runtime tests passed. Trusted local
Node/Bash fixtures executed the shell controls. Docker
command flags and identity rejection are checked with controlled observations; actual Docker
execution is unavailable locally. The owner's isolated Fedora capability probe passed, but the
full corrected Fedora preflight and offline component qualification remain pending.

## Fixture stdin correction after the Bash-capable image probe

The Fedora retry at 55ecaf4 verified the exact cached Linux/amd64 image, then ran 362 tests
and stopped with five errors during protocol calls. The fixture worker now reached readiness
but exited 0 with empty stderr before completing requests. No CODER-97 journal entries were
present. The fixture docker run command omitted -i, closing stdin before the interactive
host request/response sequence. Add -i and require it in the command regression check.
The actual qualifier already specifies -i; its source/profile, runtime pin, worker, task and
oracles are unchanged by this correction. Preserve the failed logs, all markers and both pauses.
Local validation: all 27 targeted repository/runtime tests passed. Actual Docker stdin lifetime
and the full corrected preflight remain to be checked on Fedora; no model or Compose ran.

## Confirmed noexec scratch mount and task-specific executable fixture area

The corrected Fedora preflight at 9e3db24 completed the protocol but rejected the trusted
reference: argument handling and source format passed; every group invoking mock Docker failed
the command-trace assertion. No CODER-97 service launch was shown. A separate isolated probe
returned mock_error=EACCES, null status and /tmp options rw,nosuid,nodev,noexec,relatime.
Thus the trusted mock executable could not run from the existing /tmp mount.

Add a separate /shell-fixtures tmpfs, bounded to 64 MiB with rw,exec,nosuid,nodev,mode=1777,
only for this task's fixture and qualifier containers. Leave their /tmp configuration and all
historical runtime/Session profiles unchanged. Pass that fixed scratch root explicitly to the
shell worker; reject unapproved roots. Trusted local no-Docker fixtures retain /tmp. The actual
qualifier inspects the exact declared scratch mount before starting the worker, records it in
the receipt and fingerprints the changed task runtime/worker/qualifier sources. Keep image,
stdin, non-root identity, no network/socket, read-only source/runner mounts, capability drop,
no-new-privileges, resource limits, original 68-byte script, task contract and all oracles.

Validation: all 29 targeted local repository/runtime tests passed, including exact scratch
inspection refusal and unapproved-root rejection. The full 364-test model-lab suite also passed.
Local shell execution uses trusted Node/Bash; actual Docker is unavailable locally. The owner's
noexec probe is real Fedora evidence; the corrected executable scratch profile and full Fedora
preflight/component qualification remain pending. No downloads, inference, real Compose or
production changes; both pauses and all historical attempt markers remain intact.

## CODER-97 verified; bounded repository-script model trial prepared

Fedora component receipt aa7b90d27360ef4b44ec15699873e9fd4a55964867e2987ee5429ac5e40ae3de
qualified the exact cached Bash image/executable scratch profile with eight public/eight private
controls and owned cleanup; no inference or real Compose ran. Both coding pauses remain set.

[REPOSITORY_NATIVE_TRIAL.md](REPOSITORY_NATIVE_TRIAL.md) prepares CODER-98: bind that exact
receipt and all sixteen raw reports, then controlled native one-edit/repair integration before
one bounded existing Next trial against the original pinned scripts/update_all.sh. Same fixed
model resources/sampler; eight requests, two complete submissions, one repair, current source
and mandatory tests, host-derived completion and separate private acceptance. All source changes
remain disposable review artifacts. No model final echo, downloads, real deployment or worker
enablement. Original target/task/oracles and all historical qualification profiles stay intact.

All 22 targeted native tests and all 386 local model-lab tests passed. Local actual Bash control
execution is separate from controlled Docker/HTTP/model observations. New native integration
and actual Next result remain pending on Fedora; a successful patch still needs human review.

## CODER-98 repaired success reviewed and archived

Owner receipt 25971d32bc7a7ad40cae218cae2fcb95aa8afc62fc367af1649d9b59f99c4289
reports six actual requests/responses, two submissions/one repair, public/private pass,
owned cleanup and no errors. The first candidate failed exact build exit-status checks;
the repair passed. Keep the original status awaiting_review and both coding pauses.

[CODER98_REVIEW.md](CODER98_REVIEW.md) records contract review of the exact 540-byte source
bb6d408a2b2b9c79a4b4bbe33c928ee21f6199b6778fc572711fb922f3c37a3e, archived separately
from the real updater. Local replay passed 73 public/192 existing private assertions with
fake Docker; it is not a fresh holdout or autonomous reviewer qualification. The live target
and all qualified source/profile code remain unchanged. No new inference or production change.

## CODER-99: two-file mobile policy controls prepared, no model

CODER-98 remains a reviewed repaired success. [MULTI_FILE_MOBILE_CONTROLS.md](MULTI_FILE_MOBILE_CONTROLS.md)
prepares a new contract in FBM's known mobile-updater family: extract strict primitive/safe
numeric validation and argument policy into a shared module, and require the updater to use it.
Capture the pinned public source, make the new helper explicit, bind both paths atomically and
qualify host-side assertions over in-memory native fixtures before any later model trial.

Sixteen public/private control executions discriminate baseline/reference and six mutants,
including unused helper, coercion, overflow, flag bypass, partial write and one-config-only
updates. Bind exact CODER-98 receipt/source/report/usage evidence; preserve both pauses and
old markers. Same cached Node image, no dependencies, downloads, model call or live native
project/production writes. All 19 targeted and 405 local model-lab tests passed; actual Fedora
component outcome pending. This stage does not implement or enable native multi-file coding.

## CODER-99 verified; native bundle integration prepared offline

Exact receipt e7875b779d47fd386c224d1aec3333bb5117d650b2f30487911af599b41c6bde
qualified eight public/eight private controls, owned cleanup and no errors. Reference checks
passed 163 public/164 private assertions; all 405 Fedora preflight tests passed. No model.

[NATIVE_MOBILE_BUNDLE_INTEGRATION.md](NATIVE_MOBILE_BUNDLE_INTEGRATION.md) prepares CODER-100:
exact two-file submission schemas, atomic whole-bundle source gates, current IDs, mandatory
tests, bounded helper-only repair, defensive caches, host-derived bundle terminals and one-shot
private acceptance. Controlled one-bundle/repair flows use eight turns/ten valid native calls,
three submissions and five public/two private executions across two separate fixture episodes.
No model transport or generations. Both pauses and every prior marker remain intact.

All 23 targeted and 428 local checks passed; actual Fedora integration pending. The qualified
task/worker/oracles/images and all single-file profiles remain unchanged. No downloads, paid
APIs, real native project writes or production changes. A later actual multi-file model trial
must bind the successful integration receipt first.

## CODER-100 verified; actual two-file model trial prepared

Exact integration receipt ab4a718f199c4afadc85b69f9ad9489f06301d7999121cb80a3073c5f6af34ee
passed eight controlled native turns/ten calls/three submissions across two fixture episodes,
five public/two independent executions, cleanup and no errors. Zero model requests; both pauses.

[NATIVE_MOBILE_MODEL_TRIAL.md](NATIVE_MOBILE_MODEL_TRIAL.md) prepares CODER-101: bind the
exact integration and run existing local Next for at most eight requests/two complete two-file
submissions/one repair. Current-state requests carry only current approved source and cached
public feedback after read, with full audit history saved separately. Unchanged task/oracles,
source gates, sampler, 8192-token context and resource limits; no downloads, paid APIs or live
changes. Host-derived public/private acceptance and cleanup must pass before awaiting_review.
Actual Fedora model outcome pending; controlled and model executions remain separately counted.

All 23 targeted and 451 complete local model-lab tests passed (full suite: 368.171 seconds).
Mocked model transport and real Node oracles are distinct from the pending Fedora model trial.

## CODER-101 rejected; offline saved-source diagnosis prepared

Exact receipt 440968b6372b33390476e4273d0f44b2a6ba342120ee4e06cab6e94f9511fd75
recorded six native responses, two submissions/one repair, public failure and no private
candidate execution. First submission failed wiring/CLI validation; second was a runtime
failure. Cleanup passed and no infrastructure/guard error was recorded. Preserve the failure.

[MOBILE_FAILURE_AUDIT.md](MOBILE_FAILURE_AUDIT.md) prepares CODER-102: bind both exact saved
bundles/native submissions/public histories/usage/terminal/patch, compile without evaluation
and replay the unchanged public oracle. Reference/duplicate-export/unwired/unknown-flag controls
separate compiler and behavioral observations. Six compile runs/twelve modules, six public
executions and no new independent tests or model work are expected. No generated repair,
retroactive acceptance, downloads, paid APIs, worker connection or live changes. Both pauses.
Actual Fedora audit pending; diagnosis success cannot qualify either rejected candidate.

All 79 scoped mobile tests passed in 129.056 seconds, including 14 new audit/compiler checks.
Real local compiler/public controls and mocked transport do not claim a saved-server replay.

## CODER-102 verified; controlled native compiler feedback prepared

Exact audit receipt 81a63a169d6c088324658195e0dd532e8f29f20400c9a9545b8ef1f6fe302bbc
passed six compiler runs/twelve modules and six public replays, zero private/model work,
owned cleanup and no errors. The first saved bundle compiles but fails CLI/wiring; the second
has duplicate helper export parseArgs. Both original candidates remain rejected.

[NATIVE_MOBILE_COMPILER_INTEGRATION.md](NATIVE_MOBILE_COMPILER_INTEGRATION.md) prepares
CODER-103: separately versioned native run_acceptance compiles both current files before
behavior, returns bounded exact compiler evidence and skips behavior on invalid syntax.
Source gates, atomic bundles, current-state requests, budgets and host-derived/private
acceptance remain. Controlled trusted one-fix/helper-repair flows use five compiler runs,
three public/two independent fixture executions; no model or generated repair. Both pauses.
Actual Fedora integration pending; no downloads, paid APIs, live changes or promotion.

All 23 new checks passed; a diagnostic rerun of all 102 scoped mobile checks passed.
An earlier unchanged simulated-repair test failed once and passed in isolation. One existing
100 ms VM timeout was observed in the rerun; its relation to the earlier failure is unconfirmed.
No oracle or time limits changed. Fedora preflight remains required before offline execution.

## CODER-103 verified; actual compiler-assisted continuation prepared

Exact integration receipt e60c347c0f259ea9a3ddea2f09c03988e54cb93d29bfb8a9b9c5ba87808c71d2
passed eight controlled turns/ten calls/three submissions, five compiles/ten modules,
three public/two independent fixture checks, cleanup and no errors. Zero model requests;
all 102 Fedora mobile preflight tests passed in 492.302 seconds. Original candidates rejected.

[MOBILE_COMPILER_CONTINUATION.md](MOBILE_COMPILER_CONTINUATION.md) prepares CODER-104:
bind exact integration/native histories/packets/raw diagnostics/host reports, then run existing
local Next from the exact rejected second bundle with compiler-aware feedback. At most eight
requests/two complete bundles/one repair; same sampler/resources/context and host acceptance.
Record this as assisted continuation, never a fresh or retroactively successful original trial.
Controls run before inference; actual work is counted separately. Both pauses remain required;
no downloads, paid APIs, live changes, worker connection or promotion. Actual Fedora outcome pending.

All 17 new checks and all 119 scoped mobile tests passed (63.913 seconds for the suite).
Model responses in unit tests are mocked; actual Fedora continuation outcome remains pending.

## CODER-104 rejected; exact entry-guard/flag causal audit prepared

Exact continuation receipt 5b77e9a56396958094bf2410417fb6c630eee5672d4e78a5966ed85265f3adfc
recorded six native responses/two submissions/one repair. Both submissions compiled; first
failed CLI/wiring, final failed five public groups. No private candidate tests; cleanup and
all guards passed. All 119 Fedora preflight tests passed in 573.940 seconds. Preserve failure.

[MOBILE_ENTRY_CAUSAL_AUDIT.md](MOBILE_ENTRY_CAUSAL_AUDIT.md) prepares CODER-105: replay exact
sources and compare disclosed human guard-only/flag-only/combined diagnostic derivatives.
Fixed import/value/unknown-flag observations test whether import-time CLI exit masks helper
checks and unknown flags remain accepted. Six compiles/twelve modules, six public replays,
three observation processes/twelve fixed calls; no private/model work. Derivatives are not
model repairs or accepted candidates. Both pauses; no downloads, paid APIs or live changes.
Actual Fedora causal audit pending; original failed trials remain unchanged.

All 133 scoped mobile tests passed in 81.883 seconds, including 14 new causal-audit checks.
Local controls are trusted stand-ins; exact model-source execution is deferred to server containers.

## CODER-105 verified; live observation-assisted continuation prepared

Exact causal receipt 11c62424a2a1004db17b441b85594756e980be62242d0e4d20a2096e32af5d4b
passed six compiles/twelve modules/six public replays/three observation processes/twelve calls,
zero independent/model work, cleanup and all guards. Import exit masks helper results; unknown
flags are separately accepted. Human derivatives are diagnostic only; original attempts rejected.

[MOBILE_OBSERVED_CONTINUATION.md](MOBILE_OBSERVED_CONTINUATION.md) prepares CODER-106:
add source-bound live import/value/flag observations to native feedback and supplement the
unchanged public gate. Bounded wrong-type markers avoid treating ordinary bad returns as
protocol failure. Controlled native fixtures run before inference, then actual local Next starts
from the exact rejected model source, never a human derivative. Eight requests/two full bundles/
one repair; same sampler/resources/context/deadlines. Original scores, both pauses and markers
remain. No downloads, paid APIs or live changes. Actual Fedora model outcome pending.

Local validation: all 156 scoped mobile checks passed, including 23 new observation/continuation
checks; actual Fedora model inference remains pending.

## CODER-106 unchanged submission diagnosed; CODER-107 offline recovery controls

CODER-106 receipt `35f97edd09c5e9a856e46a3f2d24cc6d8f95ee705e14001326d17982af14a7a8`
failed validation after three native responses: both proposed files were byte-identical to
rejected input, despite valid parent/paths/size and complete output. No candidate was applied,
no repair or independent acceptance ran; cleanup/guards passed. Original failure remains.

[MOBILE_NOOP_RECOVERY.md](MOBILE_NOOP_RECOVERY.md) describes separate bounded no-op feedback:
every accepted or unchanged submission spends one of two total attempts. Exact duplicates
return source-bound unchanged_source feedback without applying files or rerunning tests;
one remaining attempt may change them. Two duplicates, or failed change then duplicate,
block without an extra attempt. Strict authority/shape/size gates and old profiles stay intact.
CODER-107 binds the failed receipt and qualifies three trusted native fixture episodes offline.
No model request, download, production change or worker enablement; both pauses remain.

Local validation: all 21 new targeted checks passed (12.733 seconds), then all 177 scoped
mobile checks passed (100.734 seconds). Real Node trusted fixtures were used; no actual
model inference or uncontained execution of saved model source occurred. Fedora qualification pending.

## CODER-107 verified; CODER-108 actual counted recovery prepared

CODER-107 receipt `194280eb031f412253b95d2306174863fd91248ffa504dec5b4d0de53dead64b`
passed offline with no inference: five compiler/public/observation runs, ten modules/twenty
observation calls and one independent fixture check. Cleanup/guards passed. All 177 Fedora
preflight tests passed in 1125.789 seconds. This qualifies controls, not model recovery.

[MOBILE_NOOP_MODEL_CONTINUATION.md](MOBILE_NOOP_MODEL_CONTINUATION.md) prepares one actual
bounded episode from the exact rejected checkpoint, bound to those controlled artifacts.
Eight requests/calls, two total submission attempts including no-ops; no hidden retries.
Separate attempted/accepted/rejected counts and first-attempt/first-accepted-candidate scores.
Old grades, workers, gates, resources, sampler/deadlines and both pauses remain unchanged.
Actual model inference is pending; no downloads, paid APIs or production promotion.

Local validation: all 19 new integration checks passed in 14.168 seconds; all 196 scoped
mobile checks passed in 101.215 seconds using real Node trusted fixtures and mocked HTTP
model responses. Actual Fedora model inference remains pending.

## CODER-108 output cap diagnosed; CODER-109 exact replacement controls prepared

CODER-108 receipt `bc2b98da5d779019870ad4027bda23a5d33d1147489a8de4e10bb8176cda2f4f`
failed at turn 3: 3,072 output tokens, finish length, 2,268 prose characters and incomplete
JSON tool arguments. No submission/no-op attempt was applied; cleanup/guards passed.
All 196 Fedora preflight checks passed in 1340.221 seconds. The original failure remains.

[MOBILE_EXACT_EDIT_CONTROLS.md](MOBILE_EXACT_EDIT_CONTROLS.md) prepares an exact replacement
interface: current parent plus unique nonoverlapping old/new text for registered paths.
The host applies only those literal edits atomically to the complete current bundle, then
uses unchanged final-source/authority/tests and counted no-op rules. Missing, ambiguous,
overlapping or stale edits fail closed; truncated JSON is never repaired or applied.
Two trusted reference-derived native fixture flows qualify assembly offline, with no model
requests, saved-source repair, downloads, production changes or worker enablement. Both
pauses and historical grades/markers remain. Actual Fedora qualification is pending.

Local validation: all 220 scoped mobile checks passed in 143.824 seconds, including 24
new exact-edit/diagnosis checks. Real Node trusted fixtures were used; saved model source
was not executed on the host. Actual Fedora qualification remains pending.

## CODER-109 exact-edit controls verified; CODER-110 actual continuation prepared

CODER-109 receipt `1d1e338fdd05070fb49605bc380d7ee0e623c286dd8ca5da9ab2eab730ed810a`
passed offline: five compiler/public/observation runs, ten modules/twenty observation calls,
two independent fixture checks, zero model requests, cleanup/guards passed. This qualifies
trusted assembly/integration only.

[MOBILE_EXACT_EDIT_MODEL_CONTINUATION.md](MOBILE_EXACT_EDIT_MODEL_CONTINUATION.md) prepares
actual local Next use of the exact-edit adapter, bound to raw controls/lineage and starting
from the original rejected checkpoint, never the control fixture. Eight requests/calls and
two total submission attempts including no-ops. Same strict budgets, cached runtime,
compiler/public/supplemental/private acceptance, cleanup and final guards. Historical failures,
old source blobs/README history, both pauses and markers remain. Actual inference pending;
no downloads, paid APIs, production changes or broad/reviewer promotion.

Local validation: all 242 scoped mobile checks passed in 247.850 seconds, including 22 new
actual-transport/binding checks. Real Node trusted fixtures and mocked HTTP responses were
used; actual Fedora model inference remains pending. Saved model source was not executed on the host.

## CODER-110 failed edit diagnosed; CODER-111 read-only source prediction prepared

CODER-110 receipt `d4ac17a0efc08021c9153382209aca01f3662bbbde54db4effb4d9552a0b323a`
records a cosmetic import-only edit, unchanged failed groups and an invalid missing-match
repair. Output stayed within limits; no useful code correction or accepted repair was shown.
Cleanup/guards passed; all 242 Fedora preflight checks passed in 1714.240 seconds.

[MOBILE_SOURCE_DIAGNOSIS.md](MOBILE_SOURCE_DIAGNOSIS.md) prepares a directed read-only test:
one fresh-context source-cited behavior report per saved/control variant, at most two model
requests. Numeric import/unknown-flag CLI predictions are compared with independently run
isolated observations; exact current-line citations are mandatory. No edit/test/shell tool,
repair or retry is available. A human control derivative is explicit and is not a generated
repair. No open-ended review/prose truth or broad model qualification is claimed. Actual
Fedora diagnosis pending; prior grades/markers and both pauses remain.

Local validation: the 265-check mobile regression run passed (303.694 seconds); after final
host-error classification, all 24 diagnosis checks passed (19.715 seconds). Current scoped
collection: 266 checks. Actual Fedora model predictions remain pending.

## CODER-111 host startup failure; CODER-112 corrected read-only trial prepared

Exact receipt `adf375026b8a8bc2868e6ba67c609643caa9725131ae570b077a68c822516c9f`
confirms NameError before engine initialization, zero model requests/responses, completed
source/oracle controls and clean cleanup/guards. The copied readiness function lacked Trace
and time imports; startup-mocked tests missed that path. Zero prediction scores are placeholders,
not model failures. All 266 Fedora preflight checks passed in 1820.158 seconds.

[MOBILE_SOURCE_DIAGNOSIS_STARTUP.md](MOBILE_SOURCE_DIAGNOSIS_STARTUP.md) records the separate
CODER-112 wrapper, exact zero-inference receipt binding, direct real-startup unit coverage
and combined startup/oracle/mocked-report coverage. Original qualifier/marker are unchanged.
All 40 targeted diagnosis/startup checks passed (12.415 seconds); use that targeted preflight
for this correction. Same read-only questions, two requests maximum, strict grounding and
resources; no edits/retries/downloads/paid APIs. Both pauses remain; actual inference pending.

## CODER-113 — cached baseline source predictions

[Cached 30B comparison](MOBILE_SOURCE_BASELINE.md) prepares two actual read-only reports using the unchanged CODER-112 source cases, protocol, sampling and runtime budget. It binds the exact failed Next receipt and verifies the cached baseline SHA-256 before loading. It creates a new once marker, preserves all prior outcomes, and grants no source-edit, worker or promotion authority. Actual Fedora/model results remain pending until the owner runs the pinned trial.
