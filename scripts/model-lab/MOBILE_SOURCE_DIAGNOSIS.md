# CODER-111: read-only, source-cited behavior prediction after the failed edit trial

CODER-110 remains failed, receipt
`d4ac17a0efc08021c9153382209aca01f3662bbbde54db4effb4d9552a0b323a`
at `coder-tools/mobile-exact-model.g0l4sdb3/manifest.json`, development profile
`6efbb264c4c76ae330873f58fbc2e1ea57bfe5185d0950213679ed7f114ee07a`.
Five actual responses had usage; one accepted edit only reformatted an import. The same
five public groups failed. The repair's first old/new strings were identical and within
the 2,000-byte limit, but old text did not occur in the unchanged helper. Validation
correctly rejected the entire repair; no later import deletion was applied. Cleanup and
guards passed. All 242 Fedora preflight checks passed in 1714.240 seconds.

## What this experiment measures

Test source reading and behavior prediction before another editing trial. Two fresh-context
completions see only the current numbered source and the same fixed scenario description:

1. Import the updater with argv ["node","/not-a-cli"]. Predict process exit status.
2. Run direct CLI ["1.2.3","6","--unknown"] against otherwise valid synthetic native files,
   current build 5. Predict exit status and project read/write counts.

The saved candidate and a separately disclosed HUMAN control derivative for these two
behaviors are presented independently under opaque snapshot IDs. The control changes only
the known entry guard and unknown-flag rejection, using the qualified CODER-105 transforms.
It is not a model repair, candidate acceptance, or proof of unrelated functionality. Labels,
expected outcomes, prior results, author history and host controls never enter model prompts.
Both model cases use fresh two-message contexts and no conversation replay.

This is a **directed known-rule prediction exercise**, not open-ended defect discovery or
general reviewer qualification. Four numeric outputs per case are checked against actual
isolated runtime observations. No free-form explanation or prose truth is graded. A pass
cannot qualify broad coding, general review, unseen-task ability or any earlier failed edit.

## Read-only authority and source grounding

`mobile_source_diagnosis.py` offers only report_source_predictions. There are no editing,
source-navigation, shell, testing or execution tools available to the model. Complete native
arguments must address the exact current source-derived snapshot and contain four bounded
integer predictions plus two citations: the import guard and policy flag handling.

Each citation must give a registered file, inclusive 1-based line range (up to 12 lines) and
an exact contiguous source quote without line-number decorations (up to 1,200 UTF-8 bytes).
It must identify the relevant current rule lines. Stale IDs, wrong paths/ranges/quotes,
booleans-as-integers, extra fields, multiple/wrong calls, incomplete JSON and length stops
are rejected, never repaired. Wrong numeric predictions with valid source citations remain
protocol-valid but receive no correctness credit. Protocol validity and runtime agreement
are reported separately.

Host synthetic report controls accept exact source reports and reject wrong predictions,
forged quotes, stale IDs, wrong types and wrong citation scope before engine load. Those
controls do not call a model and are not counted as actual predictions.

## Exact provenance and runtime oracles

`qualify_mobile_source_diagnosis.py --base BASE` binds exact CODER-110 receipt/source/profile
lineage, both source snapshots, five raw native requests/states/responses and verified usage,
accepted literal assembly, rejected missing-match repair, applied diff and raw final compiler/
public/observation evidence. It returns the exact saved post-formatting candidate:

- Entry `b6f15baec9e0db38254ef5e24465780cedc1064458c81af892aab06f3c5a02be`.
- Helper `6a6d31c6567b9788b5c8ddba040999f88094035dc7c50391c25f9f7309696763`.
- Bundle `fedd37d42e8ea17a5bb637d5bc9440d2a6a8b771b45955b9901088fe864eb068`.

Before any model request, compile both saved/control bundles and run the existing four fixed
observations per bundle in unchanged isolated workers. Require the known behavior controls
to discriminate (saved import exit 2 and unknown CLI exit 0 with two reads/two writes;
control import exit 0 and unknown CLI exit 1 with zero I/O). Store these host results privately
from the model, then compare its predictions against them. No public-suite/private acceptance
run or source edit is performed in this experiment.

Actual oracle counts: two compiler runs/four modules, two observation processes/eight fixed
calls, zero public-suite and zero independent acceptance checks. Source text is data; saved
model code is executed only inside the already qualified server fixture containers. The
control is a new disposable copy; saved source/receipts and previous attempt markers stay intact.

## Fixed actual budget and acceptance

Exactly one completion opportunity per case, at most two actual model requests, no repair or
retry. A malformed report alone is recorded and the other independent case can still run;
a source/guard/infrastructure failure stops further work. Same cached Next/engine/runtime,
sampler, 16 physical cores, 96 GiB/no swap, 8,192 context, 768 output tokens per report,
620-second requests and existing load deadlines. Real usage is verified; wire byte bounds
alone do not prove token fit. No downloads or paid APIs.

Save raw requests/replies, usage/sampler evidence, source snapshots, host oracles and source-
cited reports. Pass requires two valid reports matching all four observed numeric outcomes
in each case, owned cleanup and final source/receipt guards. Status read_only_prediction_trial_only
still leaves model_qualified/reviewer_qualified/candidate_qualified false. Original edit
failures are not regraded and no candidate is submitted or promoted.

Use shared worker.lock and distinct coder-111-once marker; keep both coding pauses and all
old markers. No live repository/native-project/ledger changes, worker enablement, owner-service
restart or encrypted/Blackmask AI access. Fetch old Ibis object
`14406d0ed9af7d6172e5ca335a77b02e3b3f905e` for unchanged older receipt binding.
Run bind_saved(BASE) and scoped mobile checks before starting the bounded service.

Local tests use real Node trusted reference-derived stand-ins and mocked HTTP model responses,
never saved model code on the host. Actual Fedora model diagnosis remains pending.

Validation: a 265-check scoped mobile regression run passed in 303.694 seconds. After the
final host transport/sampler error-classification change, all 24 source-diagnosis checks
passed in 19.715 seconds. Existing callers/workers are unchanged; the updated diagnosis
checks also prove host sampler failure stops before a second request and is not misgraded
as a malformed model report. The resulting full scoped collection contains 266 checks.
