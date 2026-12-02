# Qualified owner task dispatch

The owner can create a task from Ibis, leave the browser, and retrieve its saved result later. A user timer selects one supported task each minute, in priority order. The existing mobile scanner and one-shot CI reviewer remain separate; the new worker shares their inference lock.

This is a bounded development adapter. It never pushes, merges, restarts production, changes production databases, or deploys. It supports only `Blackmarket-coa/free-black-market`'s `mobile/scripts/set-version.mjs`. Other owner follow-ups remain recorded without automatic execution. Expanding repository and test coverage requires another qualified adapter.

## Install

Run `python3 scripts/install_owner_dispatch.py --base "$HOME/llm-benchmark.r4fQz399"` from a checkout pinned to the reviewed commit. The installer verifies the known installed writer and connector hashes, backs up the ledger and service sources, runs isolated tests in the already-pinned WebUI image, upgrades only `ibis-ledger` and `ibis-followup-writer`, verifies that existing task/report contents are preserved, and enables `bmc-owner-task-dispatch.timer`. Any failure before completion disables the new timer and restores the service code it changed. It does not restore an old database over new owner work. Additional metadata tables are backward-compatible.

Installation is intentionally guarded against an unknown or already-upgraded service version. It stops before replacement if the source hashes differ. Live Fedora verification is required; local tests do not establish successful installation or actual Qwen generation on Fedora.

## Create from Ibis

Refresh the existing Ibis Owner Ledger external-tool connection, save it, and open a new Ibis chat. Ask Ibis to call `create_owner_followup` using:

```json
{
  "request": "fbm-mobile-version-check-001",
  "parent_request": "fbm-storefront-region-routing-001",
  "instruction": "Check current FBM main's mobile version script with the trusted nine-test suite; repair a reproduced failure in an isolated workspace if needed.",
  "acceptance": "Cite the checked commit and test receipts. If tests pass, report no edit needed. Otherwise save a scoped patch that passes all nine tests awaiting review. Do not push, merge or deploy.",
  "priority": "normal",
  "execution_profile": "fbm_mobile_version",
  "start_paused": true
}
```

This profile requires these exact instruction and acceptance templates and this approved parent. The inherited region-investigation reference provides task provenance; it is not evidence of a mobile defect. The worker separately fetches current main's three version-script inputs, verifies their Git blob identities, and tests that fresh snapshot with the trusted nine-test suite from `bd58ae5439513d96311947a05707584683bf4f57`.

Use `control_owner_followup` with `request_name`, a fresh stable `control_id`, and `action`. Supported actions are `pause`, `resume`, `cancel`, `retry` (blocked tasks only), and `priority` (also supply `low`, `normal`, `high` or `urgent`). Reuse the identical control_id and payload only when retrying the same action after a network failure. A replay returns the originally applied result plus the current task; it never reapplies an old pause after a later resume. Priority changes require a pending/paused/blocked task. Original creation retries still use the original priority.

Example resume:

```json
{"request_name":"fbm-mobile-version-check-001","control_id":"mobile-check-resume-001","action":"resume"}
```

Use `read_owner_task_by_request` for status and `read_owner_report_by_request` for the saved result.

## Execution and evidence

- Passing baseline: `completed`, a saved report and receipt, no model generation or duplicate patch.
- Failing baseline: Qwen proposes at most three bounded exact-substring edits in the one script. Tests and native project files remain outside the edit scope. All nine trusted tests must pass; the patch and report are saved as `awaiting_review`.
- Failure/incomplete response/main revision drift: `blocked`, with retained evidence; owner retry is required.
- Paused/cancelled task: ineligible; an active lease is invalidated. Cancellation prevents submission, but cannot undo an already completed operation. Containers are bounded and removed on exit.
- Worker interruption: lease expiry permits another invocation to recover the task. Token checks reject stale results.

The Node tests run without network, credentials, production mounts, or Docker socket, with read-only input, two CPUs, 512 MiB memory and bounded temporary storage. Qwen reuses the verified local launcher and 16-core allocation. The existing 40 GiB root reserve and read-only production health checks remain in force. Passing nine tests establishes only this mobile script's tested behavior, not overall FBM correctness.

```bash
journalctl --user -u bmc-owner-task-dispatch.service -n 40 --no-pager
systemctl --user list-timers bmc-owner-task-dispatch.timer
touch "$HOME/llm-benchmark.r4fQz399/owner-task-dispatch/PAUSED"
# After resolving the reason for a global pause:
rm "$HOME/llm-benchmark.r4fQz399/owner-task-dispatch/PAUSED"
```

## Validation

25 local tests cover the existing CI-review worker, task creation conflicts/concurrency, authenticated connector-to-writer calls, lost HTTP replies after commits, exact request lookup, priority selection, pause/cancel/retry, exclusive leases/recovery, stale submission rejection, source/profile withdrawal, no-op completion, a scoped repair receipt, main drift, and guarded/atomic installation helpers. Actual Node execution also verified current FBM main's nine tests and independently reproduced/fixed the original partial-write validation regression in a disposable copy. Model responses in these local dispatcher tests are fixtures; the previously deployed Qwen worker is the live inference reference.
