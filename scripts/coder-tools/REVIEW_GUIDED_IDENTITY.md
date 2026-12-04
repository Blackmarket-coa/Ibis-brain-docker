# One reviewer-guided identity repair — CODER-57

## Question and prior evidence

Can the existing Qwen/Aider configuration repair its saved identity defect when given the matching source-grounded review finding and an independently reproduced host failure? This is a known-task, assisted subtask experiment. It cannot replace CODER-56's failed first attempt, qualify the untouched inventory/reservation modules or satisfy fresh-task acceptance.

CODER-56's applied keys-only patch added validation but retained `return owner + ':' + requestId;`. The independent keys group reported `Identity tuples collide`. The 212-token author response ended normally; review returned `needs_changes`, and both cleanup flags passed. The reviewer correctly identified the key collision but falsely said a throwing awaited inventory hook still permits the subsequent stock write. Direct trusted-baseline execution confirms throws skip that write; concurrent takes can instead both succeed against one unit. A source quote alone does not validate the explanation.

## Bind and reproduce before inference

Read the exact failed CODER-56 outer manifest at `coder-tools/qualified-stages.swen5ciu/manifest.json`. Require the durable CODER-56 marker, failed/cleaned outcome, one failed identity stage, qualified component, model/engine/runtime/sampler identities and distinct retained sequence identities. The nested manifest must match its outer hash and embedded report. Independently hash every consumed source, model request/response, adapter receipt, host verification and review response. Require successful keys-only application, the exact collision failure, unchanged other modules and the saved review rejection for those same bytes. Changed, incomplete, mismatched or out-of-scope artifacts stop before inference.

Revalidate the seven-case CODER-55R receipt and retained kernel proof; reuse the image and qualified adapter/driver unchanged. Do not repeat tool installation or offline fixtures. Run the frozen reference controls, then reproduce the opening collision in an isolated Node runtime before loading Qwen. Release only the review observation whose identity area corresponds to that reproduced failure. The inventory/idempotency observations and review limitations never enter the repair prompt. Gate the complete repair message through the existing version/secret check. No reference source, test bodies, concrete test inputs or sequence identities enter the author context.

## Fixed budget and interpretation

Allow exactly **one repair completion**, at most 3072 output tokens, with only `keys.mjs` editable and the other two sources read-only in both Aider and Docker. Use existing Qwen Q8_0 weights, 16 physical cores, 48 GiB/no swap, 8192 context, seed 1 and the unchanged explicit publisher-style sampler. Verify effective sampling after the call. A no-op, application error, out-of-scope edit or invalid source stops without another completion. There are no later author stages and no additional reviewer generation; the existing saved review supplies feedback.

Run the unchanged full host suite on the repaired snapshot. Identity success requires the complete keys group on development and the existing separate unrevealed sequence; only run the latter after development identity passes. All host results remain saved. Both untouched modules must remain byte-identical. Keep `identity_repair_passed` separate from `full_package_passed`; other original module failures remain visible. An exit-0 CODER-57 result qualifies only this assisted identity repair, not the whole package or coding model. CK-16/19 stay open regardless.

Before starting, atomically create a persistent `coder-tools/coder-57-once` marker under the shared worker lock. Preserve it after success, failure or interruption. A second invocation cannot create another attempt. CODER-56 and its marker are read-only evidence and are never reset. Source/harness checks, isolated execution, the 40 GiB reserve, both pause flags and owned cleanup remain enforced. Use the default 45-minute session bound and a 55-minute persistent outer job; the repair HTTP limit stays 10 minutes. No model/image download/build, dependency installation, worker enablement, repository push or deployment occurs.

## Execution and evidence

Run once from the pinned checkout using `bmc-coder-review-repair-57.service`:

```bash
python3 -B -u scripts/coder-tools/qualify_review_guided_identity.py \
  --base "$HOME/llm-benchmark.r4fQz399" \
  --tool-receipt "$HOME/llm-benchmark.r4fQz399/coder-tools/aider-adapter.6b8dgez6/tool-receipt.json" \
  --application-receipt "$HOME/llm-benchmark.r4fQz399/coder-tools/aider-scoped-application.j_8yo95e/manifest.json" \
  --prior-receipt "$HOME/llm-benchmark.r4fQz399/coder-tools/adversarial-model-tools.twxbspgf/manifest.json" \
  --failed-receipt "$HOME/llm-benchmark.r4fQz399/coder-tools/qualified-stages.swen5ciu/manifest.json"
```

Evidence is `coder-tools/review-guided-identity.*/manifest.json`, `prerequisites.json`, the saved opening lineage, reference/opening/full host reports, released prompt/scan binding, repair request/response/application/sampler records, `repair.patch` and cleanup outcome. Originals are preserved. To reconnect, use only the journal command; do not relaunch.

Local validation: 147 checks pass with pinned Aider; plain host Python passes 132 and skips 15 package checks. Thirteen new tests exercise saved-artifact binding and tamper rejection, reviewer-area filtering, absent reproduction blocking all model work, no-op/cross-scope/runtime failures, one-completion and duplicate-attempt limits, cleanup/model-evidence requirements and correct identity-only labeling. Trusted Node controls execute the unchanged verifier on a keys-only reference repair, passing identity on both sequences while full-package checks remain false. Driver wiring uses fixture callbacks and mocked Docker; the actual CODER-57 Qwen outcome remains pending Fedora. The qualified adapter/driver, runtime scope, oracle, benchmark/reference sources, model and sampler are unchanged.

## Observed result and follow-up counterexample

CODER-57 at `0f2eba9a38047f95f45e9a407a019c3df52c1648` reported a limited identity pass on Fedora in `review-guided-identity.1916kzmx`, with full-package false, model evaluated and owned cleanup true. The author finished normally at 431 completion / 3035 prompt tokens. Its actual repair substitutes `%3A` for colons; `('a:b','c')` and `('a%3Ab','c')` still collide. The original fixed inputs missed literal escape tokens and are identical across both sequence runs. Preserve the recorded limited-test pass, but reject the patch as a full identity-contract repair. [CODER-58](IDENTITY_AUDIT.md) prepares separate expanded post-generation checks with no inference and no changes to the historical verifier or receipts.
