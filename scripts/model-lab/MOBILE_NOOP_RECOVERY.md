# CODER-107: explicit unchanged-submission feedback, qualified offline first

CODER-106 failed before applying any candidate. Receipt
`35f97edd09c5e9a856e46a3f2d24cc6d8f95ee705e14001326d17982af14a7a8`
at `coder-tools/mobile-observed-continuation.csrcgyje/manifest.json` records three
usage-bearing native responses, zero accepted submissions/repairs, initial-only tests
and no independent acceptance. Cleanup and guards passed. All 156 Fedora preflight
tests passed in 922.057 seconds.

The final native submit_candidate used the exact current parent and valid complete
paths/fields. Source sizes were 4,288/3,741 UTF-8 bytes (8,029 total); both were within
limits. Usage was 4,727 prompt plus 2,681 completion tokens (7,408 total), finish tool_calls.
The proposed source hashes exactly matched rejected CODER-104 final source:

- Entry: `91a8729931f27d7de1091dc71bf6c993cb6ae55e11f15d81400641c4ac26de4b`.
- Helper: `6a6d31c6567b9788b5c8ddba040999f88094035dc7c50391c25f9f7309696763`.

The original unchanged-source guard correctly rejected this no-op. It remains a failed
attempt. No proposed source was applied or behaviorally accepted.

## Separate recovery policy

`mobile_noop_episode.py` defines `mobile-unchanged-submission-recovery-v1`, wrapping
the qualified observed episode. The original adapters and CODER-106 grade are unchanged.

Every valid submission attempt, accepted or identical, spends one of **two total attempts**.
An exact no-op returns bounded `unchanged_source` feedback: current snapshot, source/bundle
hashes, unchanged paths and attempts remaining. It applies no source, registers no snapshot,
does not clear public feedback, and runs no new compiler, behavior or observation work.
There is no fake candidate and no synthetic model repair. Malformed/partial/extra-path,
oversized, stale-parent or revoked-authority submissions still fail closed.

After one no-op, at most one attempt can submit changed complete files. Mandatory fresh
public/compiler/observation checks still follow every accepted edit. Two no-ops exhaust
and block, with no private acceptance or extra request. A failed changed candidate followed
by a no-op also exhausts; it cannot gain another repair. Two changed attempts keep the
existing one-repair semantics. All future actual requests/native calls must remain within
the existing eight-call budget; this offline component does not start such a trial.

Current-state packets retain the rejection until a changed candidate is accepted. They
include explicit attempted/accepted/rejected counts without old source histories, private
cases, human diagnostic source or raw exception strings. Attempt counts cannot reset after
feedback. The dedicated completion adapter distinguishes exhausted rejection from a tested
candidate terminal. The old live transport is not silently switched to this adapter.

## Exact historical binding and trusted controls

`qualify_mobile_noop.py --base BASE` first verifies the exact CODER-106 receipt hash,
prior successful causal-audit lineage, frozen code/profile, failed grade/counters, immutable
initial source, all three raw request/state/response and verified-usage artifacts, exact
current parent/schema and byte-identical proposed files, plus an empty continuation diff.
It reads saved model source as data. The historical attempt is not retried or rewritten.

Then three controlled native episodes run using the unchanged isolated compiler/public/
observation workers: no-op then trusted reference, two no-ops, and failed trusted mutation
then no-op. Both blocked cases reject a third attempt and further packet. The successful
fixture gets one independent check; blocked cases get none. These are trusted fixture
choices, never generated model repairs or model quality evidence.

Across the three fixtures: 11 turns, 14 native calls, six submission attempts (two accepted,
four identical rejections); five snapshots/compiler/public/observation executions, ten
modules, twenty observation calls, one independent fixture check. Counts are aggregate
across three distinct episodes, each at most five calls and two submission attempts.
Controlled packets/histories/terminals and source-bound reports are saved for review.

## Operation and acceptance

This stage performs **zero model requests**, creates no model-engine/client container,
downloads no weights/images and changes no live repository/native project. Only fixed
Node fixture containers run on Fedora with the existing image/isolation/resources.
Keep both pauses, owner services/ledgers and previous markers intact. Use the shared worker
lock and distinct `coder-107-once` marker; never reset `coder-106-once`.

Offline pass requires all three controls, owned cleanup and final receipt/source guards.
It qualifies only controlled feedback/accounting, not model recovery or general coding.
Actual local-model integration, effectiveness, review and promotion remain unqualified.
Fetch historical Ibis object `14406d0ed9af7d6172e5ca335a77b02e3b3f905e` for old source binding.
Run `bind_failed(BASE)` and the scoped mobile suite before starting the bounded service.

Local tests execute only trusted reference-derived stand-ins through real Node. Exact saved
model-source execution is restricted to server containers; no generated code runs on the host.
The earlier local VM timing sensitivity remains recorded, with no relaxed limits.

Local validation: all 21 new targeted checks passed (12.733 seconds), then all 177 scoped
mobile checks passed (100.734 seconds). Real Node trusted fixtures were used; no actual
model inference or uncontained execution of saved model source occurred. Fedora qualification pending.
