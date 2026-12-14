# CODER-109: exact replacement controls after a truncated whole-bundle submission

CODER-108 failed, receipt `bc2b98da5d779019870ad4027bda23a5d33d1147489a8de4e10bb8176cda2f4f`
at `coder-tools/mobile-noop-model.n4u8vffo/manifest.json`. Integration controls passed;
three actual responses had usage. Turn 3 reached its 3,072-token output cap with 4,812
prompt tokens (7,884 total, within the 8,192-token context). It produced 2,268 prose
characters and a 9,065-character submit_candidate argument string whose JSON was cut
inside a string. finish_reason was length; the existing required-native guard rejected
it as RequiredCallMissing before dispatch. No attempt/candidate/rejection/repair was
applied, and no-op recovery was never reached. Cleanup and guards passed. All 196 Fedora
preflight tests passed in 1340.221 seconds. The failure remains recorded.

## Exact edits, same complete-bundle authority

`mobile_exact_edits.py` adds a separate `mobile-exact-replacements-v1` adapter around the
qualified no-op/observed episode. submit_candidate accepts current parent_snapshot_id
and 1-8 edits, each exactly {path,old,new}. Paths must be one of the two registered files;
old must be nonempty and occur exactly once in the original current file, including
overlapping occurrences. new is literal replacement text and may be empty for deletion.
Both old/new are capped at 2,000 UTF-8 bytes each, 6,000 combined bytes over all edits.

Every edit targets the same original parent; no chaining through another edit's output.
Overlapping ranges, missing/ambiguous matches, extra keys/paths or stale authority fail.
The host copies the current complete two-file bundle, applies only literal replacements
in reverse offset order and validates the whole result before publishing. It never
chooses a repair, guesses a match, uses fuzzy matching or normalizes source text.
If any edit fails, no part is published and no new gate/snapshot is registered.

Final limits remain 6,000 UTF-8 bytes per file, 9,000 combined, nonempty files, permitted
control characters and lines up to 2,000 characters. The existing parent/source gates
still guard before and during registration. All fixed workers/oracles remain unchanged.
The complete bundle is authoritative, even when only one file changes.

The same two-total-attempt accounting applies to accepted and unchanged results. An
identity edit returns unchanged_source without applying/executing anything and consumes
an attempt. Two such attempts block. Accepted edits require fresh compiler/public plus
supplemental observations and one-shot independent acceptance. Truncated/malformed tool
calls remain rejected before dispatch; partial model output is never completed or applied.

The packet asks for native arguments directly, without prose or whole-file retransmission.
It retains current sources/public feedback, current-ID schemas and strict budgets. A trusted
fixture's two-edit argument object is 405 UTF-8 bytes versus 5,662 for its whole reference
bundle. That byte comparison is not a model token estimate or proof of future quality.
No output/context limit or acceptance criterion is increased.

## Offline qualification only

`qualify_mobile_exact_edits.py --base BASE` binds the exact failed CODER-108 receipt,
prior qualified lineage, frozen source/profile, three raw request/state/response/verified
usage artifacts, unchanged starting source, empty continuation diff and the saved output
cap/invalid-argument diagnosis. It reads malformed output as data and neither extracts
partial files nor regrades the original failed attempt.

Two native fixture episodes use explicitly trusted reference-derived guard/unknown-flag
mutations, NOT the saved model source. One applies two exact replacements atomically; the
other fixes only the guard, tests the remaining flag failure, then performs one helper edit.
Both reach the known reference and independent fixture acceptance. These are controlled
choices, not generated repairs, saved-source edits or evidence of model capability.

Aggregate controls: eight turns/ten native calls/three accepted submission attempts,
five snapshots/compiler/public/observation executions, ten modules/twenty observation calls
and two independent fixture checks. Save native packets/history, literal edit arguments,
complete immutable bundles, source-bound test reports and controlled terminals separately
from the failed historical receipt. No model engine/client or model request is started.

Offline success requires both trusted controls, owned cleanup and final source/receipt
guards. It qualifies deterministic assembly and native integration only. Actual model
use of the interface, efficiency, source quality, review and broad coding remain unqualified.

## Operation

Use the existing cached Node runtime and unchanged isolated worker/resource/deadline
profile; no image/model download or paid API. Keep both coding pauses, owner services/
ledgers, old attempt markers and original model grades intact. Shared worker lock and
new coder-109-once marker; never reset coder-108-once. No production/live native-project
writes, worker enablement or AI access to encrypted/Blackmask sources.

Fetch historical Ibis object `14406d0ed9af7d6172e5ca335a77b02e3b3f905e` for older binding.
Run bind_failed(BASE) and the scoped mobile suite before the bounded offline service.
The 3,072/768 output limits, 8,192 context and eight-request/two-attempt actual-trial
budgets remain unchanged for any future separately qualified model integration.

Local checks execute real Node trusted reference-derived fixtures, never saved model code
on the host. Earlier local VM timing sensitivity remains recorded without relaxed limits.
Actual Fedora qualification is pending.

Local validation: all 220 scoped mobile checks passed in 143.824 seconds, including 24
new exact-edit/diagnosis checks. Real Node trusted fixtures were used; saved model source
was not executed on the host. Actual Fedora qualification remains pending.
