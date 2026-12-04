# Fixed three-stage coding workflow — CODER-54

CODER-53 qualified the corrected Aider application receipt offline on Fedora at commit `1793ead8414e580084a2b4c617ddcc6c8a223542`. Its manifest is `coder-tools/aider-application.dsn5jfz9/manifest.json`: five real-image cases passed, with no model calls and coding paused. Reuse the exact adapter source/image and verify its retained artifacts; do not rebuild the environment or repeat that full qualification.

Prior Qwen and Hermes attempts on this disclosed synthetic reservation task failed. Saved-artifact inspection confirmed that Hermes received the requirements and all three proposed replacements were applied; generated logic retained the defects. CODER-54 evaluates an assisted workflow, not a larger model, another seed search, an extension of those attempts or a new unseen task.

## Human-authored stages and independent gates

The coordinator supplies a fixed public-contract focus, rather than asking the model to invent or approve its own plan. Each fresh Aider call sees the public contract and three current files, but one file is mounted writable and the other two read-only. A response that addresses another file is rejected by the host even if Aider catches an I/O exception. The original qualified adapter code itself is unchanged and its source SHA must match CODER-53.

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

The exact source/image must match the successful retained CODER-53 receipt, including all five fixture artifacts and host file checks. Before loading Qwen, run two small offline probes in the existing image: a known keys edit succeeds when only keys is writable; the same edit is rejected when keys is mounted read-only and only inventory is writable. Runtime mount inspection, a saved filesystem-denial error, unchanged source bytes and the expected rejected process/receipt are required. These are synthetic completions with no model call. The host does not assume Aider's reflection flag is set for every I/O failure; the pinned package can report a filesystem exception through another path.

Each generated snapshot is released through the existing secret/version gate before execution and before reuse as the next author input. Model code runs only in inspected isolated Node containers; the host keeps the verifier outside candidate/model control. Test checkpoints and final receipts persist in the attempt directory. A checkpoint is evidence, not permission to restart a budget after interruption.

## Execution and evidence

```bash
python3 -B -m unittest discover -s scripts/coder-tools -p 'test_*.py' -v
python3 -B -u scripts/coder-tools/qualify_staged_reservations.py \
  --base "$HOME/llm-benchmark.r4fQz399" \
  --tool-receipt "$HOME/llm-benchmark.r4fQz399/coder-tools/aider-adapter.6b8dgez6/tool-receipt.json" \
  --application-receipt "$HOME/llm-benchmark.r4fQz399/coder-tools/aider-application.dsn5jfz9/manifest.json" \
  --prior-receipt "$HOME/llm-benchmark.r4fQz399/coder-tools/adversarial-model-tools.twxbspgf/manifest.json"
```

Use the pinned persistent systemd launcher. New evidence is under `coder-tools/staged-reservations.*`: outer manifest, `scope-probes/receipt.json`, and `comparison.*/manifest.json` plus its `progress.json`. Per-stage receipts bind application, sampler, scope, source and independent groups. `returned-snapshot.patch` exists only when the workflow returns a candidate; after exceptions inspect the current edits and stage artifacts. Models remain unqualified until actual model receipts and all acceptance gates agree. Original failed attempts remain unchanged.

Local validation: all 122 checks passed in the pinned Aider environment. New checks exercise the fixed stage sequence with actual Node reference fixtures and verified normal process exit, failed/regressing stages, no repairs after failure, cross-file/no-op rejection, unrevealed failure despite reviewer approval, complete typed host evidence, hidden-data separation, retained component/artifact binding and actual Aider handling of a simulated read-only filesystem error without network access. Plain host Python passes 113 checks and skips nine isolated-package checks. Actual Docker write-scope probes and model/stage outcomes remain pending Fedora; no broad coding pass or worker enablement is claimed.
