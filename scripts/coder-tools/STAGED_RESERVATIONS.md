# Fixed three-stage coding workflow — CODER-54

CODER-53 qualified the corrected Aider application receipt offline on Fedora at commit `1793ead8414e580084a2b4c617ddcc6c8a223542`. Its manifest is `coder-tools/aider-application.dsn5jfz9/manifest.json`: five real-image cases passed, with no model calls and coding paused. This historical receipt binds the adapter source tested at that commit. The scope correction below changes the adapter source and therefore requires a new offline receipt in the same image; do not rebuild the environment.

Prior Qwen and Hermes attempts on this disclosed synthetic reservation task failed. Saved-artifact inspection confirmed that Hermes received the requirements and all three proposed replacements were applied; generated logic retained the defects. CODER-54 evaluates an assisted workflow, not a larger model, another seed search, an extension of those attempts or a new unseen task.

## Human-authored stages and independent gates

The coordinator supplies a fixed public-contract focus, rather than asking the model to invent or approve its own plan. The intended workflow gives each fresh Aider call the public contract and three current files, with exactly one editable and the others provided as read-only context. CODER-54 enforced the Docker mounts but incorrectly passed all three files to Aider as editable. The correction uses separate editable/read-only API arguments and validates every raw declared path before application. See the failed-run record and CODER-55 below; no further model trial is launched here.

| Stage | Sole writable file | Required cumulative host groups |
| --- | --- | --- |
| Identity | `keys.mjs` | `keys` |
| Inventory | `inventory.mjs` | `keys`, `invalid_quantities`, `conservation`, `rollback_interleaving` |
| Reservations | `reservations.mjs` | All ten original groups |

Run the unchanged ten-group host suite after every edit, with the original development sequence. Intermediate full-suite snapshots can report failure because later modules are still broken; separate `PHASE ... required checks: PASS/FAIL` messages determine whether the next stage may start. This staging does not weaken the final acceptance: all ten development groups, the separate unrevealed sequence, fresh grounded review and owned cleanup must pass. Earlier groups must remain passing at later gates. Invalid or incomplete runtime/test reports cannot advance a stage.

The original broken-source and both reference controls run first. The public contract, original/reference sources, host verifier and Node worker stay hash-frozen. Hidden test bodies, reference source and sequence identities never enter model prompts or mounts. Intermediate test feedback is not sent back to the author. The next stage receives accepted source and its public focus; a failed stage prevents later author calls. A changed file outside scope or unchanged/no-op response also stops the workflow.

## Fixed budget and provenance

Allow at most **three author completions, one per file, with no repair or phase restart**, then at most one fresh schema-constrained Qwen review. This changes decomposition, write scope and aggregate generation budget relative to earlier attempts, so any difference is a workflow result, not proof of a single causal factor or raw model improvement. The planner is explicitly human-authored. A pass remains known-task development evidence; unseen repository tasks, repeated runs and broader readiness stay open.

Reuse the existing Qwen weights and verified publisher-style profile from CODER-51: 16 physical cores, 48 GiB/no swap, one slot, 8192 context, 3072 output tokens per author call, seed 1 and explicit sampler values. Verify effective parameters after each completion. The reviewer uses the same weights in fresh messages, temperature 0 and a 1024-token output limit; it receives no stage history, scores, feedback or seeds. This is not independent-model judgment. Reviewer approval cannot override a failed test or unrevealed sequence.

Default 10-minute request and 45-minute comparison-session bounds remain. The outer persistent job allows 65 minutes for setup/cleanup. Both coding pauses, the shared generation lock and 40 GiB reserve remain enforced. No model download, Docker pull/build, package installation, active-worker integration or production application change occurs.

## New write-scope qualification before inference

[CODER-55](AIDER_SCOPED_QUALIFICATION.md) qualifies the changed adapter source offline in the existing image: five existing application cases plus selected-file success and cross-scope response rejection before any write. A separate trusted Node process proves the selected mount is writable and an excluded mount rejects writes with EROFS. This separates adapter enforcement from the kernel permission test. Retained artifacts must match the exact adapter source/image before future model use. The historical CODER-53 receipt cannot qualify changed adapter bytes.

Each generated snapshot is released through the existing secret/version gate before execution and before reuse as the next author input. Model code runs only in inspected isolated Node containers; the host keeps the verifier outside candidate/model control. Test checkpoints and final receipts persist in the attempt directory. A checkpoint is evidence, not permission to restart a budget after interruption.

## Observed CODER-54 failure — preserve this attempt

The Fedora attempt at `8e5fb61392bba97c141f1d0ccba032c1ed37264e` stopped during the identity author stage. Evidence: `coder-tools/staged-reservations.7zv37u2x/comparison.qnm431y5`. Both reference controls passed and the original failed as expected. The single author response finished normally (1183 completion / 2684 prompt tokens), but proposed blocks for all three modules, including duplicate keys blocks and an initial no-op reservations block. No source changed. The adapter recorded completion false and stopped on the no-applied-edit guard. Later stages, candidate behavioral grading, the candidate unrevealed sequence and review did not run. This is an ungraded stage/application failure, not a 0/10 result. Owned cleanup passed and both coding pauses remain required.

The integration mistake was in the harness: Docker allowed only keys writes while Aider's `fnames` classified all three files as editable. That scope mismatch is corrected separately; it does not establish why the model retained incorrect logic. The proposed key function still concatenated colon-delimited strings, so `(a:b, c)` and `(a, b:c)` collide even after string validation. Do not relabel this attempt as passed or silently restart its fixed budget.

## Next execution

The offline [CODER-55R qualification](AIDER_SCOPED_QUALIFICATION.md) has now passed twice on Fedora. [CODER-56](QUALIFIED_STAGES.md) is a separate trial with its own fixed budget and the exact new component receipt. It reuses the seven offline cases/kernel proof rather than running them again. The old CODER-54 command remains omitted to avoid restarting a spent attempt. No worker is enabled.

Local validation of the scope correction: 127 checks pass with pinned Aider 0.86.0, including actual request messages with editable/read-only content separated, mixed allowed/forbidden blocks rejected before all writes, fuzzy retarget rejection and receipt binding. Plain host Python passes 115 and skips 12 isolated-package checks. Fedora's seven container cases and independent kernel probe remain pending. The original host verifier, benchmark/reference sources, public contract, thresholds, model files and sampler have not been changed.
