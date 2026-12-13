# CODER-102: exact saved mobile failure audit, no inference

CODER-101 completed its bounded native episode but failed both submissions. Its exact
receipt is `440968b6372b33390476e4273d0f44b2a6ba342120ee4e06cab6e94f9511fd75`,
at `coder-tools/mobile-model-trial.2qki786m/manifest.json`.
Six native model responses, two submissions and one repair were recorded. The first
submission failed public wiring and CLI validation; the second failed to initialize.
No private candidate acceptance ran. Cleanup passed and no infrastructure/guard error
was reported. All 451 Fedora preflight tests had passed in 595.196 seconds.

All model replies finished with native tool calls, not output truncation. Observed maximum
prompt-plus-completion usage was 6,700 tokens within the unchanged 8,192-token context.
These observations distinguish the recorded source failures from transport, budget or
preflight failures; they do not prove general model or runtime quality.

## Audit scope

`audit_mobile_failure.py --base BASE` binds the exact rejected receipt, CODER-100/99
lineage and unchanged code profiles, both applied two-file bundles, native submission
responses, actual usage receipts, public test histories/raw reports, final terminal and
saved patch. It reads each artifact through the existing private-file/hash checks.
The two saved bundles are replayed byte-for-byte in new isolated source gates. No source
repair, new completion, private candidate test, retroactive acceptance or worker enablement.

Four trusted controls precede the two saved bundles: reference, duplicate helper exports,
unwired entry and ignored unknown flag. Each receives a compile-only check of both modules
and one fixed public behavioral replay. Expected successful audit work totals six compiler
runs/twelve modules and six public executions, with zero independent executions.

The first saved bundle must again compile and fail wiring/CLI groups. The second must
produce a duplicate-export diagnostic in the helper and remain a runtime failure in the
unchanged public worker. A reference failure or nonreproducing saved failure blocks the
diagnostic pass. Audit pass means verified diagnosis only; both candidates remain rejected.

## Compile diagnostics

`mobile-syntax-worker.mjs` uses the cached Node VM compiler on both approved texts.
It never links or evaluates candidate code and never imports candidate dependencies.
Loops, spoofed exceptions and import declarations cannot execute during this check.
Each process accepts one fixed syntax operation; it has no paths, source text or commands
as request arguments. File/aggregate source bounds and the existing container profile apply.

Only fixed categories `none`, `duplicate_export`, `syntax_error` and a bounded ASCII
duplicate-export identifier can leave the compiler. The host validates the complete schema
and attaches exact source/bundle hashes. Raw compiler exception text, stack traces and
guessed source locations are not diagnostic authority. Parse success is not linking,
export wiring, behavioral correctness, native-project release or security certification.

The provided final source independently shows duplicate named exports: exported function
declarations followed by another export list for those same names. It also lacks the entry
re-exports required by the contract and filters unknown flags rather than rejecting them.
The added no-args condition is outside the CLI function and does not handle normal script
invocation. These are source-review findings, not claims that final behavior ran past its
compiler failure. Do not fix only syntax and assume the remaining contract is satisfied.

## Isolation and operator use

Use the existing source gate, unchanged mobile worker/public oracle and cached pinned Node
image. No model engine is started; no weights are read for inference, new images downloaded,
paid APIs called, live native project files modified or production/owner services changed.
The VM compiler is inside the container boundary, not a replacement for isolation. Private
legacy reports are read only for receipt binding; no new private execution is authorized.

Both coding pauses, owner ledgers/services and all earlier attempt markers remain.
The shared worker lock and new `coder-102-once` marker prevent overlap/repeated audits.
Recheck source/receipt authority and owned container cleanup before accepting diagnosis.
Errors are recorded by phase/type without serializing candidate exception strings.

Run the scoped `test_mobile*.py` suite for the mobile task, bundle, transport and new audit.
Local tests use real Node compilation/public oracles with trusted synthetic stand-ins for
the absent server artifacts and mocked container/model transport where appropriate.
They never claim a replay of the actual server source. Actual Fedora audit remains pending.
Fetch historical Ibis object `14406d0ed9af7d6172e5ca335a77b02e3b3f905e` alongside the exact
qualification pin, as unchanged legacy receipt binding requires it.

This stage does not connect compiler feedback to model tools or authorize more repairs.
A later integration/model experiment must remain separately recorded and bounded.

Validation: all 79 scoped mobile tests passed in 129.056 seconds, including 14 new
compiler/audit checks. Existing 451-test Fedora preflight success remains historical evidence;
this stage does not claim a newly executed full 465-test suite or actual saved-server replay.
