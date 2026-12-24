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
  `launch` and `poll` and must not be supplied by the model or API. A live
  adapter must durably bind service identity/request/lease, launch within the
  shared worker lock, poll existing job receipts, and authenticate independent
  tests/review/integration before returning bytes and grades. Launch occurs under
  the owner write lock; it must initiate work quickly, not wait or re-enter the
  owner DB. No relaunch on uncertain outcomes. If claim exists but a service or
  receipt cannot be located, block for operator recovery rather than generating
  again. Pauses/cancellation block new launches and settlement; stopping an
  in-flight service remains the adapter's responsibility.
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

Next integration: supply the sealed Fedora worker adapter with durable launch
identity, lease/pressure and pause handling; then connect the read-only owner
status/artifact interface and trusted draft-only GitHub publisher. Keep existing
production pauses until approval and runtime gates pass.
