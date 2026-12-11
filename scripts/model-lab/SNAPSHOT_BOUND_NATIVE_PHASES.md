# CODER-87/88: exact current snapshot IDs in native schemas

## Verified CODER-86 failure

Receipt: coder-tools/required-native-episode.wn1xd5a6/manifest.json, SHA-256
`045298ca08a3a506f55311a4cb77f679255da01cd644c6a1efebc45c7cd12f74`.
The policy controls passed. One actual request/response with usage, zero source submissions,
parses or behavioral executions, owned cleanup true, no cleanup/guard error. First failure:
bind_evidence, turn 1, no submission, ValueError/phase_failed. The required API setting was
accepted and produced a native read_source call on this turn; later phase enforcement and
broader behavior were not evaluated.

Assigned/current: 48ca03a563cc5ef8e8cd4a2cad31ba601606648e01baf5ec873fdb933d89202f
Requested:        48ca03a563cc5ef8e8cd1a2cad31ba601606648e01baf5ec873fdb933d89202f

The model changed one hexadecimal character. Its argument matched the generic 64-hex pattern
but not current authority, so the host correctly rejected it before releasing source. Preserve
that call and failed receipt; never substitute the correct ID into saved or live model arguments.
PR 36 is merged. This was an argument-binding failure, not a new candidate/test failure.

## Narrower schema, same host authority

SnapshotBoundEpisode subclasses the qualified DiagnosticEpisode. Its tool definitions are
fresh deep copies with exactly one allowed string in each target field's enum:

- read_source/run_acceptance: snapshot_id equals the exact current approved snapshot.
- submit_candidate: parent_snapshot_id equals the exact current parent.

Preserve the original type/pattern, required fields, source limits and additionalProperties=false.
Reject unexpected tool/schema shapes. Refresh definitions from the episode's current snapshot
after every immutable submission; do not cache an old enum or mutate the original schemas.
The existing host dispatcher, state machine, exact-ID validation, source/copy/authority checks,
secret gates, budgets and independent verdict checks remain unchanged. No fuzzy matching,
normalization, correction, new scope or synthesized tool call is introduced.

Keep required/exact-function tool choice from CODER-86. Engine argument-enum enforcement remains
unverified until the actual trial; local tests prove request construction and host rejection.
If the pinned engine ignores/rejects the new schema, stop without fallback, retry or extra budget.

## Combined offline controls and optional actual trial

Bind the exact CODER-86 failed receipt, source fingerprint, previous lineage, raw first request/
response and empty diff. Re-extract assigned/current and requested IDs and require the observed
one-character mismatch plus a real read_source call under tool_choice=required. Offline
CODER-87 verifies all phase schemas exclude that wrong ID and preserve original definitions.
Default mode is offline-only, no model/source execution, new coder-87-once.

--with-model combines those controls first with one new CODER-88 configuration trial under
coder-88-once and the existing worker lock. No extra offline service/receipt-copy step. Start
from exactly the same saved syntax-invalid source, prompt, required-tool policy, execution
profile, diagnostic path, model/images/sampler/seed/context/caps and permissions as CODER-86.
Only target-ID schema constraints change. Do not put old IDs, reference fixtures, private
acceptance, guides or former author rationale into model context.

Maximum eight requests/native calls, two submissions/one extra repair, current-version tests,
independent final acceptance once after public pass without another feedback cycle, genuine
usage, cleanup and final authority/source/receipt checks. A pass remains assisted known-task
work awaiting review; broad model/candidate/worker/unseen qualification stays false. Preserve
all prior scores/markers. Unsupported constraints or invalid/no-op/stale calls stop.

Retain inspected engine/Node boundaries, read-only models/source/runner, no published model
port, 16 physical cores, 96 GiB engine with 128 GiB available RAM, fixed Node memory/CPU/heap/
protocol bounds, disk reserve/headroom, source/code guards and 50-minute outer service. No new
download/install, paid service, model/weight change, production/owner-service change, encrypted
content or worker enablement. Both coding pauses remain required.

Local tests use controlled transport/scanner/host observations and actual Node parsing. They
are not pinned-engine enum enforcement or actual model repair results. README records counts.
