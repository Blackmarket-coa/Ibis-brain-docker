# CODER-85/86: mandatory native phases, then optional bounded actual trial

## Exact failed attempt

CODER-84 receipt: coder-tools/model-diagnostic-continuation.z2ybp5zq/manifest.json,
SHA-256 `58ed1af31f85ad6337be5d4d2b23e7d08f5630c6f7a3bb20fc9664dccb4828a9`.
Three real requests/responses, one parser execution, zero behavioral executions, zero accepted
submissions/repairs, owned cleanup true, no cleanup/guard error. The parser returned the exact
saved duplicate declaration at line 64. Next then returned a truthful failure summary instead
of invoking the only offered tool, submit_candidate. The mandatory edit/test completion guard
correctly rejected this early final. No changed code or candidate behavioral score exists.
Failure metadata: development_tests, turn 3, submission null, phase_failed; root ValueError.
Do not conflate active_phase=final_guards after cleanup with the original failing operation.

Bind exact receipt/code lineage, actual native history, turn-3 response/request and empty diff.
Require the original request to have tool_choice=auto with only submit_candidate offered and
the final answer to match the actual failed initial snapshot. Preserve the failed result,
all raw evidence and coder-84-once. No saved response is rewritten or accepted retroactively.

## Narrow request-policy change

The system prompt and functional contract remain the CODER-84 text. Same approved source,
qualified syntax/test tool, immutable episode, shared dispatcher, parser, oracles, model/image
pins, sampler/seed, context, token caps, permissions, source/authority/resource guards and
budget. Change only the API's native-tool selection policy while mandatory work remains:

- Initial read/test phase: tool_choice=required, with only those two approved tools offered.
- Exactly one authorized action: force that exact function name and unchanged schema.
- Terminal phase after required edits/tests: no tool schemas or tool_choice field.

The host still validates finish_reason=tool_calls, then native IDs/names, argument duplicate
keys, phase, batching, source/parent/snapshot, size and final executed truth through the
unchanged dispatcher. Do not fabricate a native call from JSON/prose/markup. A missing native
call under a mandatory phase stops with required_native_call_missing; never silently change
back to auto, retry, weaken acceptance or extend budget. Invalid/no-op edits still stop.
Request constraints do not guarantee correct code or arguments.

## Safe combined invocation

Offline CODER-85 replays the exact premature final against every mandatory phase and validates
initial/single-action/terminal policy construction. These checks prove host policy and request
shape, not enforcement/support by the existing pinned llama.cpp engine. The actual trial itself
must establish engine behavior; an unsupported API or ignored constraint fails without fallback.

Default command is offline-only, no source execution/model call, new coder-85-once. --with-model
runs those same controls first, then one separately budgeted CODER-86 configuration trial under
coder-86-once and the existing worker lock. No separate offline service/receipt-copy step is
required. The new profile is an outer request-policy/code fingerprint; the qualified source/
syntax/test execution profile remains exactly CODER-83's c70efd... digest.

The actual trial starts from the exact same saved syntax-invalid source as CODER-84. No reference,
old author rationale, fixture repair, guide or private tests enter context. The model must read,
test, submit and test current immutable versions. Maximum eight model requests/native calls,
two submissions and one additional repair after the first new submission. No new repair is
awarded to the historical attempt. On public pass, run the unchanged independent final check
once without more model feedback. Root success needs genuine usage, honest completion, public/
private pass, cleanup and final receipt/source/authority checks; status is awaiting_review only.
No broad candidate/model/worker qualification, unseen-task claim or production release.

Keep 768/3072 dynamic caps, effective sampler verification, 8192 context, full-message byte cap,
16 physical cores, existing 96 GiB engine/128 GiB available-RAM check, restricted Node runtimes,
40 GiB disk reserve plus headroom and bounded internal/50-minute outer service. Verify existing
shards and images, never download/build/install. No paid API, production/owner-service change,
weight change, worker enablement or encrypted/private content. Both pauses remain set.

Local controls use real Node parsing with controlled transport/scanner/host reports. They are
not actual engine enforcement or model repair results. README records final local counts.
