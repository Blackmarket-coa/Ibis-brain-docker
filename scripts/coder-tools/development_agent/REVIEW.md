# Authenticated development review (opt-in)

This is the read-only side of the approved owner-development workflow.
It is independent of the Fedora worker adapter and adds **no** registration,
execution, approval, retry, publication, merge or deployment operation.

## API contract

Both existing authenticated apps can optionally expose the same operations:

- GET /development/status?request_name=... — owner status, component IDs,
  component status and attempts, whether scheduler state exists, and the
  reviewed path-to-SHA256 index. The index is empty until awaiting_review.
- GET /development/artifact?request_name=...&path=... — only while the
  approved owner record is awaiting_review, return exact verified file bytes
  in base64 with their SHA256 and exact relative path.

Both return deployment_authorized=false. The owner identity, current policy
bytes, plan digest, scheduler config, complete saved review, actual outbox
receipts, response/artifact digests and approved paths must agree. Response
text, internal receipts, leases, absolute host paths and unrelated ledgers
are not exposed. An uninitialized registered plan reports pending without
creating a scheduler database. No mutation is performed; reads use SQLite
mode=ro/query_only transactions (live WAL sidecar access may be required).
A missing scheduler after review, changed policy or tampered receipt blocks
retrieval; it does not create replacement state.

The connector uses the existing owner authentication and the existing
private writer authentication. The upstream is fixed, proxy and redirects
are disabled, responses bounded and schema/identity/digest checked again.
Artifacts are limited to 1 MiB, matching the scheduler's existing ceiling.
Review does not approve publication, and bytes are data, not executable tools.

## Private staging setup (not an installer)

By default, neither application attaches these routes. A subsequent authorized
staging setup must make the exact reviewed development_agent package importable
in both apps, using read-only trusted code, and set:

- Writer: IBIS_DEVELOPMENT_READ_DIR to the **absolute** private scheduler
  directory, mounted read-only at the matching location. The existing ledger
  and policy paths remain unchanged. Its existing writer key is required.
- Owner connector: IBIS_DEVELOPMENT_REVIEW_ENABLED=1, only on the existing
  owner-authenticated connector application. No new public listener, mount of
  production state into a test container, credentials or network permission.

Do not rerun an older installation script or alter installed production code
just to enable these routes. No production setup change is included in this PR.
The trusted deployment must verify the actual auth and mount boundaries, live
SQLite WAL reads, legacy routes, and owner status/artifact retrieval on private
staging before seeking production authorization.

## Regression

Package-free host CI includes test_development_review.py. The HTTP adapter
tests additionally require FastAPI/httpx and use private SQLite fixtures and
the actual writer/connector source, with in-process authenticated requests
and no network access:

    PYTHONPATH=scripts:scripts/coder-tools python -B -m unittest discover -s scripts -p test_development_review_api.py -v

The tests do not qualify the actual installed Fedora connector, production
auth, server deployment, or a model's general capability.
