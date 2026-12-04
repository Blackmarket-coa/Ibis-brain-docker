# Corrected application receipt qualification — CODER-53 (offline)

The saved CODER-52 request included the required stock, tuple identity, frozen receipt and pending-conflict clauses. The owner's supplied raw response and applied patch match across all three files, with Aider reporting each file applied. The response itself retained delimiter-colliding keys, claimed inventory only after an asynchronous hook, and reused pending reservations without checking payload conflicts. The separate partial-application reporting bug does not explain that failed attempt. CODER-52 remains failed at 5/10 groups with `needs_changes` and verified owned cleanup; it is not rerun.

## Qualification scope

CODER-53 executes the corrected adapter from the new pinned Git checkout using the existing qualified Aider image, with no image build/pull, model download or inference. The original owner-attested component receipt and immutable image ID/identity/owner label must match. Both coding pauses, the shared worker lock and 40 GiB reserve remain required.

Five actual-package fixture containers run serially, each with no network, read-only root, 1001:1001 identity, 2 CPUs/2 GiB/no swap, dropped capabilities and no new privileges. Only three individual synthetic source files plus owned state are writable; the runner is read-only. Existing runtime inspection enforces the actual mounts, image and resource profile. Model completions are fixed fixture text supplied in memory; there is no HTTP transport or model-weight mount.

The cases are a valid single-file edit, rejected unknown filename, rejected shell block, two valid file edits, and one valid plus one unmatched block. The partial fixture must retain exactly the observed partial source, report completion false and preserve the malformed-response/reflection evidence. It does not retry, roll back or execute the generated code. The host independently checks all three resulting files and the expected status/transport/guard fields, in addition to the container fixture assertions. A negative fixture being rejected is an expected component-test success, not a model failure or a coding pass.

The new wrapper's normal completion requires a complete single response, declared/applied edits, no Aider application error and no pending reflection. Actual changed files are recorded separately from Aider's reported paths, which can include a failed block. These receipt semantics do not replace independent behavioral tests.

## Execution and evidence

```bash
python3 -B -m unittest discover -s scripts/coder-tools -p 'test_*.py' -v
python3 -B -u scripts/coder-tools/qualify_aider_application.py \
  --base "$HOME/llm-benchmark.r4fQz399" \
  --tool-receipt "$HOME/llm-benchmark.r4fQz399/coder-tools/aider-adapter.6b8dgez6/tool-receipt.json"
```

Use the pinned persistent systemd launcher. New evidence is `coder-tools/aider-application.*/manifest.json`, including the adapter source SHA-256, reused image/receipt binding, five fixture/host receipts, artifact hashes and owned-container cleanup. `models_evaluated=false`, `worker_connected=false` and `automatic_coding_enabled=false` remain explicit. A component pass qualifies this exact tested adapter in its isolated execution context; it does not update active Ibis containers, install a shared production checkout, connect the paused workers or deploy application code. GitHub merging is distinct from running this pinned server check.

Local validation: all 112 checks passed in the pinned Aider environment, including all five actual-package command fixtures with socket connections denied and the host post-file checks. Plain host Python passes 104 checks and skips eight isolated-package checks; all five real-container cases are mandatory in the Fedora job. Corrected Docker execution/receipts remain pending Fedora. Prior failed model attempts and their original evidence remain unchanged. No further model generation is requested by this step.

## Fedora qualification completed

CODER-53 at `1793ead8414e580084a2b4c617ddcc6c8a223542` passed all five real-image cases in `coder-tools/aider-application.dsn5jfz9/manifest.json`. The 112-check host preflight passed 104 and skipped eight isolated-package checks as expected. The job finished successfully after owned cleanup and post-run guards; every case used fixed fixture text with no model call. Coding stayed paused. This supersedes the pending-Fedora statement only for the component scope. [CODER-54](STAGED_RESERVATIONS.md) stopped at identity application without a graded candidate. Its Docker/API scope mismatch requires the new offline [CODER-55 qualification](AIDER_SCOPED_QUALIFICATION.md) for changed adapter bytes; preserve the historical CODER-53 receipt and failed model attempt.
