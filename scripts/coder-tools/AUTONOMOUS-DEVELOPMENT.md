# Continuous autonomous development — first bounded execution scope

The owner authorizes the reviewed runner once, not an issue-specific solution
catalog. Existing discovery keeps collecting issues, plan items, CI and service
signals. This runner automatically selects currently open FBM issues and still
unchecked plan items from the approved discovery parent, ranks the exact current
repository source inventory, then asks Qwen4 to select a file. It is not a
finite-choice system. There are no host-authored solutions or reference patches.

For each selected one-file subtask:

1. Pin main, the exact source blob, the task identity, and the discovery text.
2. Separate test-planning inference proposes bounded literal JSON tests with
   genuine failing cases and passing preservation cases. Trusted host validates
   test schema, executes the full module in the existing isolated local image,
   and requires the red/preservation split. A fresh same-model role reviews
   whether these tests demonstrate the discovery requirement.
3. Freeze the plan and tests, verify the host's approved execution scope and
   current main, and admit the exact owner plan. The author writes actual
   unique-anchor edits to the source. No model can select a tool command or
   a different write path. No test changes are permitted.
4. Run the same frozen tests and compare module export/import surface, then
   request a fresh semantic review. Up to two durable attempts, with failures
   and feedback preserved. A restart cannot blindly reissue a claimed attempt;
   completed grades can be reconciled into the owner review outbox.
5. Deliver verified exact staged source bytes to the existing authenticated
   owner review API. Publication, merge, and deployment are separate actions.

Initial scope is **one existing FBM TS/JS/TSX/JSX source module**, existing
exported functions with JSON-compatible arguments/results, and literal mocked
import boundaries. Existing test image and exact TypeScript compiler are
required. No real network, browser, DB, shell, package installations, production
mounts, actual checkout writes, or new dependencies. Model-generated code is
only executed inside the disposable test container; the VM is not an isolation
boundary. Security-sensitive paths, new files, arbitrary multi-file features,
CI/log-driven repair and full integration suites are not qualified. The
discovery queue preserves unsupported work. A scoped repair does not resolve
the entire issue or plan item. Independent execution of model-proposed tests
is not independent ground truth; model review is a separate role, not a
different model/human. Human review remains required.

## Operations

Run `bash scripts/coder-tools/install_autonomous_development.sh` as
blackmarket inside the exact reviewed merged IBIS checkout. It retires the two
old finite dispatcher timers, checks old inference is inactive and leaves the
legacy pauses and discovery cadence intact. An ordinary-user systemd service
runs the fixed pinned Qwen4 engine using the existing 16-core allowance,
shared worker lock, resource/production guards, memory ceiling, and fixed
loopback endpoint. No new sudoers entry. The service processes up to three
backlog signals per invocation, reuses the same model runtime within a run,
and schedules again ten minutes after completion. No new model downloads.

Inspect: `sudo journalctl -u ibis-autonomous-development.service -n 80 --no-pager -o cat`.
Pause future runs: `touch ~/llm-benchmark.r4fQz399/development-autonomous/PAUSED`.
Resume: remove only that pause file when approved. Previous finite queue
records, failed claims, artifacts and review receipts are not reset. A prior
admission is not eligible for this worker unless it has this workflow's frozen
plan for the current main. Terminal blocked work is recorded with a reason
and isn't attempted again for the same commit; fresh discovery after main
changes can be re-evaluated if never admitted. An interrupted plan without a
sealed plan is not blindly replayed. Inspect or explicitly reconcile old
admissions and interrupted work rather than deleting evidence.

Reported wall time includes planning, authoring, bounded retries, test execution,
same-model review, and owner settlement within each run. It excludes human
review, merge/deployment and subsequent full integration testing. Local fixture
tests validate schema/flow, including two unrelated work items, actual durable
owner settlement and retry; they do not qualify real model output, Fedora
container execution, full app behavior or general autonomy. First live
acceptance is two genuinely unprepared discoveries reaching review with
model-authored repairs; blocked tasks do not count.
