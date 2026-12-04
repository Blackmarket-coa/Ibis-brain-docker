# Offline CSV runtime qualification — CODER-60

CODER-59's generated parser stalled on an unquoted newline and exhausted Node's heap. The saved report was incomplete, and the fixed workflow stopped before repair, holdout candidate verification or review. Preserve its manifest/source/datasets and durable attempt marker. This is a model-generated runtime defect plus an evaluator observability gap; no production failure has been established.

CODER-60 qualifies a separate runtime without model loading, downloads, image builds, candidate editing or worker integration. The frozen CODER-59 task, independent oracle, worker and pin file are unchanged. Its outcome remains failed. This component pass cannot qualify a model or retroactively complete the failed trial.

## Deadlines and failure evidence

The new worker applies a 250 ms VM deadline to the entire synchronous operation: invocation, output validation, freshness/mutation checks and JSON serialization. Ordinary parser throws remain ordinary test values. A VM timeout is an explicit fatal operation result, never a successful malformed-input rejection. The worker exits after timeout instead of reusing its context. Module evaluation remains separately bounded. VM alone is not a security sandbox.

The host limits each reply to two seconds (startup five seconds), bounds protocol frames, checks source/authority while waiting, and aborts on EOF, timeout or malformed frames. The existing inspected non-root/network-none/read-only-root/no-swap Docker boundary remains mandatory at two CPUs and 512 MiB; Node's old-space heap is additionally capped at 128 MiB. These limits are intentionally not raised to accommodate a loop. Async/event-loop stalls and other faults remain subject to the outer host/container controls.

Capture container state before stopping it and again after stopping. Require unchanged ownership before stop, retain the bounded stderr tail and full runtime log, and distinguish `candidate_call_timeout`, `node_heap_exhausted`, `container_oom_killed`, initialization failure, unexplained exit, host deadline and protocol errors. A forced-stop exit is not proof that the candidate exhausted memory. Guard/authority revocation aborts the experiment rather than becoming a candidate defect. Failure reports state that behavioral checks are incomplete and cannot pass the old acceptance or feedback validator. Cleanup or final guards can invalidate the entire component qualification.

## One offline attempt

Under the shared worker lock and both existing pauses, verify the saved failed CODER-59 manifest and its bound source/runtime/development artifacts. Reconstruct the development dataset independently and check its saved input hashes. Copy only the same three synthetic sources through the existing source/secret gate; never mount the old evidence tree into a candidate container or write to it. Preserve its checked hashes before and after the run.

Run controls for a passing reference, an ordinary failing baseline, an infinite synchronous parser, an infinite returned-array getter, allocation-driven memory exhaustion during separately bounded startup and invalid syntax. Require complete behavioral reports for the first two and the expected typed incomplete runtime failure for the others. Then replay the exact saved candidate with its original development dataset; require rejection through the call deadline. No repair or review follows. A component pass means these runtime controls and rejection worked, **not** that the saved candidate passed.

Create `coder-tools/coder-60-once` atomically and retain it after every outcome. New evidence is `coder-tools/csv-runtime.*/manifest.json`, with gated source receipts, per-case logs, before/after state and host reports. Do not remove either CODER-59 or CODER-60 marker to relaunch.

From a verified checkout of the reviewed pin:

```bash
python3 -B -u scripts/coder-tools/qualify_csv_runtime.py \
  --base "$HOME/llm-benchmark.r4fQz399" \
  --failed-receipt "$HOME/llm-benchmark.r4fQz399/coder-tools/fresh-csv.ht8gk1x5/manifest.json"
```

Use user unit `bmc-coder-csv-runtime-60.service`, with a 15-minute start deadline. Keep both coding pauses set, no ports published, all application/production services untouched, and no coding worker enabled. Fedora qualification passed as recorded below. Tests execute trusted synthetic native Node fixtures locally; Docker lifecycle and source-binding checks are separately tested with controlled fixtures.

Local validation: 185 tests ran, 170 passed and 15 pinned-package checks were skipped because Aider is absent from this workspace. Fifteen new checks exercise native Node reference/baseline/frozen results, call and output-getter loops, startup heap exhaustion, invalid syntax, typed failures, guard/ownership rejection, before/after Docker state, evidence binding, duplicate prevention, component-only success and cleanup invalidation. No local Docker or model qualification is claimed.

## Actual Fedora result — qualified component

The owner supplied the completed CODER-60 log at pin `29e5b84c19906b64067a54588d28cb78d6f87b78`. Reference passed; baseline failed behaviorally; infinite call and output getter timed out; heap-growth produced `node_heap_exhausted`; syntax produced `initialization_failed`; and the unchanged saved parser timed out. The unit finished with `CODER-60 PASS: runtime controls qualified; saved candidate remains failed`. Evidence: `/home/blackmarket/llm-benchmark.r4fQz399/coder-tools/csv-runtime.sg0rtljr/manifest.json`. Both pauses stayed set, with no inference or production change. Reuse this exact receipt in [CODER-61](FRESH_FORM.md); do not repeat completed qualification or reinterpret the component pass as a coding-model pass.
