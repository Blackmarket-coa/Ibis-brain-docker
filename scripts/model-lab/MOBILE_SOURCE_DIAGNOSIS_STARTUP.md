# CODER-112: correct the zero-inference source-diagnosis startup failure

CODER-111 failed before any model request. Exact receipt
`adf375026b8a8bc2868e6ba67c609643caa9725131ae570b077a68c822516c9f`
at `coder-tools/mobile-source-diagnosis.dwrknuf8/manifest.json` records protocol controls
passed, error_type NameError, no engine_phase, zero model requests/responses and
models_evaluated false. Both source/control compiler and observation oracles completed:
two parses/four modules, two observation processes/eight calls, zero public/private
acceptance checks. Owned cleanup and final guards passed. The 266-check Fedora preflight
passed in 1820.158 seconds. Placeholder zero prediction scores are NOT model failures.

## The implementation error

The copied CODER-111 readiness wrapper referred to Trace and time without importing them.
The first missing name, Trace, stopped before verify_model or engine creation. Importing
Trace alone would expose the second missing name, time, at the health deadline. Prior
integration tests mocked ready_engine, leaving this actual startup path untested.
This is a harness error, not evidence about source-reading competence.

Keep the original qualifier and failed marker byte-identical. A separate
qualify_mobile_source_diagnosis_fixed.py imports Trace and time explicitly and owns the
CODER-112 engine/client labels. It reuses the unchanged source packet, report validation,
source cases, protocol controls and HTTP report transport. The readiness body has only
stage-specific label changes and the required imports; resources/deadlines stay fixed.
No previous receipt, source profile or model grade is rewritten.

## Exact failed-attempt binding

Before any new work, bind the exact failed CODER-111 SHA, original source/profile/lineage,
no-inference flags and zero model request/response counts. Verify both saved source copies,
raw compiler/observation reports, host prediction controls and pre-inference case snapshots.
Require no model-case artifacts, answers or model errors. Treat prior prediction quality
as unassessed. The saved CODER-110 code-correctness failure remains failed separately.

The corrected trial uses the SAME two read-only variants/questions/report rules as planned
for CODER-111: saved post-formatting candidate and human control derivative for the disclosed
import/unknown-flag behaviors. One fresh-context native report per case; at most two requests,
768 output tokens each, no edit/shell/test tool, no repair/retry. Exact current source citations
and observed numeric outcomes are mandatory. No open-ended review, prose-truth verification,
broad reviewer/coder promotion or source changes are claimed, even on a passing result.

Original saved input bundle remains
`fedd37d42e8ea17a5bb637d5bc9440d2a6a8b771b45955b9901088fe864eb068`.
The new profile/IDs record this startup correction and prior zero-inference attempt; they
do not turn CODER-111 into a successful model trial.

## Startup coverage and targeted preflight

New tests call the real corrected ready_engine, rather than replacing it:

- Reproduce historical missing Trace before any engine operation and missing time after
  supplying Trace, using fake engine operations only.
- Exercise warm health 503 -> 200, deadline expiry and an exited engine.
- Check pinned engine/image selection, read-only model mount, 16 threads, 8,192 context,
  one slot, 96 GiB engine memory and the isolated HTTP client.
- Run real startup plus real Node source/control oracles and mocked HTTP reports together.
- Preserve prediction/citation/truncation/sampler/cleanup/lineage guards and one-shot markers.
- Bind a historical NameError receipt produced by executing the broken readiness path with
  trusted source fixtures, verifying that cached-weight verification/model requests never run.

All 40 targeted source-diagnosis tests passed in 12.415 seconds: 24 existing protocol/oracle
checks plus 16 startup/fixed-run binding checks. The full legacy 266-check suite already
passed on Fedora for the prior pin; no old code blobs are changed. For this import/startup
correction, the server preflight runs test_mobile_source_diagnosis*.py (40 checks), avoiding
another full legacy regression run. Unit readiness uses fake engine operations, not a real
model; actual startup/inference remains pending on Fedora.

## Operation

Same cached model/engine/images, sampler, 16 physical cores, 96 GiB/no swap, 8,192 context,
620-second request and existing load deadlines. No downloads or paid APIs. Compile/observe
both variants before engine load, hold host oracles out of model prompts, keep host failures
separate from invalid model reports, and enforce owned cleanup/final source guards.

Use shared worker.lock and new coder-112-once marker; never reset coder-111-once. Keep both
coding pauses, owner services/ledgers and all original grades. No production/native-project
writes, candidate submission, worker enablement or encrypted/Blackmask AI access. Fetch old
Ibis source object `14406d0ed9af7d6172e5ca335a77b02e3b3f905e` for prior receipt binding.
A successful result remains read_only_prediction_trial_only with model/reviewer/candidate
qualification false. No actual model predictions have been observed yet.
