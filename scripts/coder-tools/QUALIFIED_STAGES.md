# Qualified-scope Qwen workflow trial — CODER-56

## Prerequisite now verified on Fedora

CODER-55R at `9bb136ce8f56a165693e2a42dc7f5a57fcc9e453` passed two separate offline invocations. Both ran all seven expected application cases and the trusted kernel probe: selected-file writes succeeded and the excluded-file write was rejected. Evidence is `coder-tools/aider-scoped-application.wi80wcne/manifest.json` and `coder-tools/aider-scoped-application.j_8yo95e/manifest.json`. Reuse the latter receipt. These passes used no model and kept workers paused. The 130-check Fedora preflight passed 115 and skipped 15 package-specific tests as expected.

The preceding failed CODER-55 manifest confirmed `Adapter addressed a file outside its stage scope`, models not evaluated and owned cleanup complete. That failure remains preserved. The host validation correction accepts only the unchanged synthetic rejection; actual forbidden changes and failed model edits remain rejected. CODER-54 also remains failed at its identity application stage with no graded candidate. Neither result is relabeled by the component passes.

## Separate trial and fixed budget

CODER-56 is a new trial of the fixed human-authored workflow with corrected and qualified Aider editable/read-only context. It is not a restart or continuation of CODER-54's spent budget. Evidence identifies `experiment=CODER-56` and uses a new `qualified-stages.*` directory. Known-task assistance and human decomposition are disclosed; this cannot satisfy unseen-task or autonomous-planning acceptance.

The existing staged evaluator and immutable behavioral oracle are reused. At most three author completions are allowed, exactly one per file, with no repair or stage restart:

| Stage | Sole writable file | Required host groups |
| --- | --- | --- |
| Identity | `keys.mjs` | `keys` |
| Inventory | `inventory.mjs` | `keys`, `invalid_quantities`, `conservation`, `rollback_interleaving` |
| Reservations | `reservations.mjs` | All ten original groups |

The unchanged full host suite runs after each edit. The cumulative required groups determine advancement. A failed required group stops later authors; invalid/no-op/out-of-scope application stops the attempt. Final success still requires all ten development groups, the separate unrevealed sequence, fresh grounded review and owned cleanup. A fresh same-Qwen review may also document a valid but behaviorally failing snapshot; approval cannot override failed tests. At most one reviewer completion is allowed. Review uses fresh messages with no stage history, test feedback or seeds; this is not independent-model judgment.

## Reuse, resources and scope

The launcher requires the seven-case scoped receipt and verifies retained adapter source, image, fixture artifacts, host file comparisons and kernel proof. An older five-case application receipt is insufficient. This receipt binding replaces repeating the offline qualification; no fixture containers or image setup are run again. The frozen original and two reference behavioral controls remain necessary for the actual model experiment.

Use the existing Qwen Q8_0 weights and publisher-style sampler, 16 physical cores, 48 GiB/no swap, 8192 context and 3072 output tokens per author completion. Effective sampling is checked after each author response. Review uses temperature 0 and a 1024-token output budget. Default 10-minute author requests and the 45-minute comparison bound remain; the outer persistent job allows 65 minutes for setup and cleanup. No model/image downloads, builds or package installation occur.

Both coding pause flags, the shared generation lock and 40 GiB reserve remain required. The model only sees the approved synthetic source and public contract. Generated code runs in inspected isolated Node containers; the independent verifier/reference sources remain outside its control. This job does not connect a worker, push application code, merge or deploy. Prior attempts and their receipts remain intact.

## Execution and evidence

Use the pinned persistent `bmc-coder-scoped-stages-56.service` launcher:

```bash
python3 -B -u scripts/coder-tools/qualify_scoped_stages.py \
  --base "$HOME/llm-benchmark.r4fQz399" \
  --tool-receipt "$HOME/llm-benchmark.r4fQz399/coder-tools/aider-adapter.6b8dgez6/tool-receipt.json" \
  --application-receipt "$HOME/llm-benchmark.r4fQz399/coder-tools/aider-scoped-application.j_8yo95e/manifest.json" \
  --prior-receipt "$HOME/llm-benchmark.r4fQz399/coder-tools/adversarial-model-tools.twxbspgf/manifest.json"
```

Retain the outer `qualified-stages.*/manifest.json`, nested `comparison.*/manifest.json`, progress checkpoints, author requests/responses/application evidence, source hashes, host results, effective sampler and review. Before creating evidence or starting inference, CODER-56 atomically creates `coder-tools/coder-56-once` under the shared lock and records the attempt path and budget. That marker remains after failure or interruption; a second invocation is rejected before comparison. Do not delete or reset it. Checkpoints are evidence, not permission to restart a spent generation budget. Reconnecting to the journal never requires relaunching the unit.

Local validation: 134 checks pass with pinned Aider; plain host Python passes 119 and skips 15 isolated-package checks. Four new launcher tests verify exact scoped-receipt requirements before comparison, reuse without repeat probes, a separate experiment identity/evidence directory, unchanged generation caps, a persistent single-attempt guard, no implicit repairs/relaunch and unchanged worker-disabled flags. The actual model outcome remains pending Fedora. CK-16 and CK-19 remain open.

## Observed CODER-56 outcome

At `bb4b5d3b6796260d3d5e3fd9e322257366b56ef2`, Fedora reached behavioral grading and failed the required identity group with `Identity tuples collide`. The actual keys-only patch added string validation but kept the delimiter-concatenated key. Author output ended normally at 212 completion / 2722 prompt tokens. Later author stages stopped, review requested changes and both cleanup flags passed. Evidence is `qualified-stages.swen5ciu/comparison._8jaf_f1`; preserve it and the CODER-56 marker as failed. The reviewer identified the real key defect but also made an incorrect throwing-hook claim about the untouched inventory module. [CODER-57](REVIEW_GUIDED_IDENTITY.md) prepares one separately budgeted repair using only the independently reproduced identity finding. Its outcome is pending and any pass is scoped to assisted identity repair.
