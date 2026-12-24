# Staged owner-to-draft workflow (not installed)

Use this after the owner explicitly approves a real, bounded development
assignment. GitHub main is the source of truth for approved code; the running
server is a separately qualified deployment snapshot. No automatic deployment
or production restart is implied by a merge.

The initial workflow handles one or two independent existing FBM source files,
using finite trusted edit alternatives (the approach exercised in AJ/AM).
It does **not** support arbitrary generated code or arbitrary repository-wide
development yet. The trusted planner supplies an immutable private pack with
actual source bytes, red-green requirements and independent tests, not model
code. Each choice consists of exact host-authored full-file UTF-8 bytes;
the prompt exposes the requirements and choice diffs, but not reference
choice, reviewed set, or test output. Sources/choices are base64 in the pack.

## Private pack and trusted inputs

Place `pack.json` and `test.mjs` in the dedicated runtime root's private
`prepared/` directory (owner-only mode 0700). Freeze and independently approve
the SHA-256 of the entire pack. No reference or test file enters the inference
service. The pack has exactly these fields:

- request, base_commit (pinned FBM main), capacity (1 or 2)
- image (existing exact local image ID `sha256:...`), harness_sha256
- tasks: one or two entries with id A/B, exact path, base bytes,
  requirements, choices (ID -> complete candidate bytes), reference choice ID,
  reviewed choice IDs, checks (explicit independent boolean check names)
- integration_checks: explicit regression/composition check names.

Review every choice before marking it reviewed. A reference must be reviewed
and independently pass all checks. Baseline must fail at least one check per
task; preserved/integration checks must be green. The checker runs the
trusted Node harness in a pinned local dependency image; no image pull,
network, production mount, credentials, model-provided commands or executable
model output. The harness receives `/lab` and the image's dependency working
directory as positional arguments and can read `/lab/A.txt`, `B.txt` (as
applicable) and `request.json` (expected byte hashes). It must emit exactly one
line `IBIS_CHECK=` followed by JSON
`{"artifacts":{"A":"<sha256>"},"checks":{"A":{"named_check":true},"integration":{"named_check":true}}}`
with all configured tasks/checks and exact actual SHA-256s. Other inputs or
missing/invalid receipts are infrastructure blockers, not model failures.

Before running a live pilot, check image provenance and dependencies and use a
trusted harness which actually exercises production-equivalent contracts.
The adapter does not claim unit tests are a browser, live database, full
repository suite, or general semantic review. Docker container creation and
cleanup are bounded and scoped to the full returned container ID; uncertainty
requires operator reconciliation. Existing legacy pauses and the global
worker lock remain mandatory.

## Trusted lifecycle

`StagedDevelopment.fedora(...)` assembles the sealed runner and pack.
Supply the existing operator-owned `OwnerDevelopment`, exact pinned runtime
configuration, running-container snapshot, and independently approved pack
SHA-256. Call:

1. `stage.prepare(owner_approval, source_api)` with separate actual owner
   plan approval and trusted read access to FBM. Verify main's exact Git tree
   and original bytes, then freeze red-green/composed evidence before registering.
2. `stage.tick()` on a bounded host loop; return pending while the live
   supervisor runs, keep one deterministic wave claim, retry only rejected
   components, settle and reconcile one review. Re-open the same private pack
   and runtime root after reconnect. Infrastructure failures stop without
   consuming a model retry. A model choice is admitted only if it is among
   the reviewed changed bytes and passes independent checks plus composition
   with prior verified artifacts. No source checkout writes.
3. Only when separately approved, `stage.publish(publication_approval, api)`
   rechecks and seals the final exact reviewed composition once, then calls the draft-only
   publisher. The GitHub credential belongs exclusively to the trusted
   host, provisioned after validating repository branch/CI settings. Never
   allow model or owner HTTP input to instantiate these adapters. Explicit
   owner merge and deployment remain separate actions.

The combined local regression substitutes only the runtime dependencies
(fake systemd, fake GitHub and synthetic check fixture) while exercising
the actual owner ledger, scheduler, grade/retry, runtime receipt parsing,
restart, exact review and draft publisher, with a separate command-boundary
test for the Docker adapter. The real Fedora Docker, model generation,
authentication and GitHub credential/CI acceptance must be conducted once
on the private live staging host after approval. Do not rerun the standalone
model tournament.
