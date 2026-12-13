# CODER-99: offline controls for a two-file mobile version policy task

This prepares a new multi-file contract in the known FBM mobile-updater family. It is not an
unseen-family or model-quality result. No model flag, generation, source application or release.

## Pinned source and scope

Captured from Blackmarket-coa/free-black-market commit
f77133a6c2cfa5095cb8adcce0f03fcf63a07f5d:
mobile/scripts/set-version.mjs, Git blob 84f6b4e5b50e61d8eeb4733a43c48bcb05c38c4f,
SHA-256 eb8a9ea05638d9056a44c241575b6d87bb25f812f0510b6db8ae2bd5fc5ebfdd.
fixtures/mobile-version-99.json captures the exact public GitHub source and provenance. The
runner verifies its Git blob/content and metadata, without mounting or downloading FBM.
This is a captured pinned source, not a claim of an independent server-side Git commit proof.

The second scoped path, mobile/scripts/version-policy.mjs, is a planned new module. Its initial
empty text is an explicit task seed, not an existing production file. Only these two paths may
be registered together; per-file 6000-byte and aggregate 9000-byte limits apply. Every bundle
gets one source-gate policy/binding and both files are scanned/copied before execution.

The original updater coerces marketing-version values through RegExp.test and accepts build
numbers without a safe-integer check. The task extracts parseVersion/parseBuild into the new
helper, re-exports the same functions, and routes CLI validation through shared parseArgs.
It preserves existing pure rewrite exports, monotonic build checks, leading-zero behavior and
both iOS configurations. Unknown/duplicate flags, extra args, invalid primitives and unsafe
numbers fail before native reads/writes; failed native validation leaves both files untouched.
The safe-integer bound is this task's JavaScript policy, not an app-store compatibility claim.

## Runtime and assertions

Use the existing pinned Node image/profile; no Bash, executable scratch mount, package install
or image build/pull is required. Candidate modules are linked in fresh Node VM contexts with
registered node:fs/path/url, process and console shims. Native Gradle/PBX files exist only as
in-memory strings. Reads/writes, statuses and module identities are observations; all pass/fail
assertions stay in the host verifier, which is never mounted into candidate containers.
The two module sources and trusted runner have narrow read-only mounts, non-root identity,
network none, no daemon socket, capability drop, no-new-privileges, 256 MiB/no swap, one CPU,
bounded module/function execution, bounded protocol frames and existing owned cleanup.
The container is the isolation boundary; Node VM is not advertised as a standalone security sandbox.

The reference's simulated CLI results are compared locally with actual Node CLI runs against
disposable native-project files, including a path with spaces. These are trusted references,
not arbitrary model source execution on the host. No real native projects are read or written.
The runtime deliberately exposes only registered APIs, not all Node/process behavior; this is
unit/adapter qualification, not a real OS CLI, store-upload or deployment acceptance exercise.

Eight public groups: version types, safe build bounds, cross-file wiring, CLI success, CLI
validation, monotonicity, no-write-on-failure and rewrite preservation. Three private groups:
generated values, varying native configurations and CLI boundaries. Helper-fault injection
checks that the CLI uses the helper; export-identity checks prevent an unused helper from
satisfying a two-file claim. Pure/import operations must not write native fixtures.

Eight bundles run both suites (sixteen executions): captured original plus empty planned helper,
reference, and six mutations: unwired helper, coercion, unsafe build, unknown flag, premature
write and first-iOS-configuration-only. Only the reference passes either complete suite, and
specific mutation groups must fail. Malformed adapter frames/incomplete host reports are
errors, not successful expected-negative controls. No acceptance checks are supplied to a model.

## Exact prior receipt and exit conditions

Bind CODER-98 receipt coder-tools/repo-update-native.8vmit2n3/manifest.json,
SHA-256 25971d32bc7a7ad40cae218cae2fcb95aa8afc62fc367af1649d9b59f99c4289.
Verify its strict repaired-success fields, old source/profile lineage, exact final source,
first/final/private raw host reports, finalized terminal receipt and six saved request/response
hashes with genuine bounded usage. Preserve first-submission failure and every old marker.
The new task/runtime/capture/verifier/qualifier sources form a separate fingerprint/profile.

Use the shared worker lock and new coder-99-once marker. Fetch historical Ibis commit
14406d0ed9af7d6172e5ca335a77b02e3b3f905e alongside the qualification checkout: old receipt
binding still verifies the original Ibis script's Git provenance. Both coding pauses remain.
No worker enablement, model promotion, real Docker Compose, native release or production change.
On pass, save a component-only receipt for later bounded native multi-file integration/model
qualification. No such model trial is implemented or started by CODER-99.

Validation: all 19 targeted checks and all 405 local model-lab tests passed. Actual local Node
VM/control execution and trusted real CLI checks are separate from controlled Docker/scanner
observations. Local Docker is unavailable; corrected Fedora runtime/control execution remains
pending. The existing Node image and prior profiles/code/oracles are unchanged.
