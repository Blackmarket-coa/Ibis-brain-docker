# IBIS development coordinator (opt-in)

This package brings the lab's durable development-wave and owner-ledger bridge
into the application repository. It does not install, enable, or replace any
service. The existing `fbm_mobile_version` execution profile is unaffected.

## Host integration contract

- Use the existing authenticated owner follow-up ledger and pinned parent policy.
  A trusted operator approves exact identity, policy bytes, graph and write
  scope. A digest binding is not authentication by itself. Private DB paths,
  an authenticated trusted caller and separately verified grader are required.
- `OwnerDevelopment.register` persists one immutable plan. A task has an ID,
  prerequisite IDs, one unique relative file path and a SHA-256 base binding.
  Capacity is one or two. Use two independent socket-local 8-core Qwen4 workers
  only under the existing shared host worker lease and aggregate resource guards.
- `supervisor.advance(owner, request, runner)` is a single nonblocking step.
  Call only from a trusted host controller. `runner` must implement `guard`,
  `launch`, `poll` and `cancel` and must not be supplied by the model or API. A live
  adapter must durably bind service identity/request/lease, launch within the
  shared worker lock, poll existing job receipts, and authenticate independent
  tests/review/integration before returning bytes and grades. Launch occurs under
  the owner write lock; it must initiate work quickly, not wait or re-enter the
  owner DB. No relaunch on uncertain outcomes. If claim exists but a service or
  receipt cannot be located, block for operator recovery rather than generating
  again. Pauses/cancellation block new launches and settlement; stopping an
  in-flight service on cancellation is the adapter's responsibility. Pause
  allows an already bounded wave to finish but blocks settlement until resumed.
- Verified artifacts and receipts commit atomically in the private scheduler DB.
  Only the failed task gets a second attempt; failed prerequisites block their
  dependents. All pieces must pass before creating one `awaiting_review` record.
  Review-bound artifact bytes are retrievable only from that record. No automatic
  rebase, overlapping writes, repository publication, merge or release.

## Tests

From the repository root:

```sh
python -B -m unittest discover -s scripts/coder-tools -p test_development_agent.py -v
```

The tests use the actual existing `scripts/followups.py` implementation with a
private SQLite ledger and an in-process trusted fixture runner. Existing coder
host CI discovers this test module. All source contracts are host-reviewed
reference versions from stages U/V/X/Y/AF, not a claim that every reference was
model-authored. The owner/scheduler classes derive from AD/AG; the separate
historical review-format validators are intentionally not embedded here because
the trusted grader must verify actual review receipts before settlement. The
single-step driver is new. These tests do not qualify a live supervisor, Qwen4
runtime, production scheduler, auth endpoint, repository publication, or release.

## Fedora staged runner

`fedora.FedoraWaveRunner` is an opt-in systemd adapter for the actual sealed
07D wave interface, not a second inference implementation. It requires:

- A dedicated private `model-lab-development-*` directory under the existing
  benchmark base. Copy only the three exact sealed runtime Python files from
  the successful lab archive into its `bin/` directory. Supply independently
  trusted SHA256 pins for those files, the pinned engine, and all three Qwen4
  Q8_0 shards; full verification runs at startup rather than every wave.
- The existing paused legacy workers, SELinux enforcing, unchanged trusted
  running-container inventory, existing shared worker lock, non-root operator,
  and the current explicit systemd authorization. The two socket-local
  eight-core allocation, 192 GiB aggregate memory cap, no swap, 4096-token
  bound and 1500-second service limit remain unchanged. No privilege changes,
  sudo policy changes or service installation are made here.
- Trusted host prompt preparation and isolated independent grading callbacks.
  Only frozen prompts enter the inference service; the controller hides
  previous jobs and reference material. The grader receives bound raw
  response bytes, runs under the same shared worker lease, and must return
  complete scheduler records. It must not reacquire the lease or execute
  candidates on the host. A task-specific grader is still needed; this module
  is not a general-purpose verifier for arbitrary repositories.

A durable intent precedes systemd delivery. The next controller checks the
exact unit properties, command, invocation, manifest, prompt, request and
response bytes, then seals successful service closure before stopping the
owned unit. Missing delivery, invalid evidence, failed service or exhausted
privilege is an operator blocker, never an inferred failure or an automatic
duplicate launch. A controller restart may repeat independent grade work but
cannot repeat the model generation; settlement remains idempotent. If the
global guard fails, stop the exactly owned wave where identity is provable;
do not consume a success receipt. Cancellation likewise stops only that
wave. An uncertain or cancelled wave requires explicit recovery, not an
unbounded retry. Existing legacy pauses stay in place.

Six adapter regressions exercise the real Python orchestration with fake
systemd and synthetic receipts, including reconnect, duplicate delivery,
unit/invocation tamper, response tamper, incomplete generation and guard
cancellation. These are not actual Fedora systemd/SELinux validation. The
host-specific runtime configuration, privileges, full grading callbacks and
end-to-end owner intake still require private live qualification. No merge,
deployment, production integration or additional model benchmark is implied.
