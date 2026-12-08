# Coder tool foundation — CODER-42

CODER-42 passed on Fedora on December 2, 2026; all offline fixture checks succeeded and coding remains paused. [Serena navigation qualification](SERENA.md) passed CODER-43, followed by [Qwen native navigation](MODEL_TOOLS.md), the [source/secret gate](SOURCE_GATE.md) and [source-gated Qwen navigation](GATED_NAVIGATION.md) in CODER-44/45/46. [Untrusted source and active withdrawal](ADVERSARIAL_NAVIGATION.md) passed CODER-47 in `adversarial-model-tools.twxbspgf`. The [multi-file blind repair](RESERVATION_BENCHMARK.md), CODER-48, failed output formatting and its saved candidate passed only 2/10 diagnostic groups. [Planned, schema-constrained repair](PLANNED_RESERVATIONS.md), CODER-49, produced valid output but again passed only 2/10 groups and repeated the unchanged source after feedback. The next prepared experiment is the [pinned Aider adapter comparison](AIDER_COMPARISON.md), CODER-50. Its real local offline package fixtures passed; Fedora image/runtime/model acceptance remains pending.

The owner requested stronger capabilities before expanded unattended repository work. CODER-41 verified both coding pause files; the private writer returned authenticated HTTP 200 and anonymous HTTP 401, and the ledger could read four tasks and four saved reports. The writer, ledger and report-reader containers have inherited image health checks reporting unhealthy. The report reader's own endpoint remains unverified. This installer does not recreate those services or change their health checks.

This stage supplies three pinned tools in a dedicated AI directory, outside application dependencies:

| Tool | Identity | First acceptance |
| --- | --- | --- |
| ripgrep | 16.0.0 Linux x86-64 musl archive, SHA-256 `54268ab4643c00a290a29b0086066d64b3f56236dd805ec64629a86f9bd29fd0` | Find the permitted source fixture and exclude a matching documentation fixture. |
| Gitleaks | 8.30.1 Linux x86-64 archive, SHA-256 `551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb` | Accept a clean fixture, detect a deterministic fake secret using a trusted added rule, and confirm redaction in JSON/stdout/stderr. This does not measure all built-in rules' coverage. |
| Promptfoo | 0.126.0 official image, OCI index `sha256:e8b7d4e72b78e6b1d7903a22715f624d2cd2d08be06a69e5b2b64a3b0929bc66` | Offline Echo provider: accept the correct request argument and reject three incorrect shapes/values. No model is called or graded. |

The official OCI index and the binary archive digests were retrieved from the publishers on December 2, 2026. The index includes an amd64 manifest `sha256:26def11a11932e9c22c64a792d0668a73f35dbad1568cd3c5a1b7cda5501b376`. Pinning records publisher artifact identity; it is not a claim that the artifacts are free of vulnerabilities. Retain tool licenses and the complete image identity. The runtime and transitive dependencies remain in the immutable selected image.

## Install

From a verified checkout of the reviewed Ibis commit:

```bash
python3 -B -m unittest discover -s scripts/coder-tools -p 'test_*.py' -v
python3 -u scripts/coder-tools/install_foundation.py --base "$HOME/llm-benchmark.r4fQz399"
```

No sudo or host-wide pip/npm installation is used. Installation requires the existing `owner-task-dispatch/PAUSED` and `fbm-coder-19/PAUSED` flags. It retains the 40 GiB root reserve, downloads and verifies the small binary archives, and pulls the selected Promptfoo image. It creates no persistent service, publishes no port, passes no credentials, mounts no real repository, and changes no owner task. Download logs remain in the evidence directory. If a pull fails, partial image layers may remain; no automatic Docker cleanup is performed.

Each fixture job is a temporary unprivileged container with network disabled, read-only root, dropped capabilities, bounded CPU/memory/processes and dedicated fixture/output mounts. Binary tests reuse the already-pinned Node image. Promptfoo's server is never launched; the official image is used only for its CLI, with its inherited server health check disabled for these temporary jobs. Telemetry/update/sharing options are disabled and network isolation blocks outbound requests.

After all checks pass, `coder-tools/foundation-current.txt` points to the evidence directory. Its `manifest.json` records downloads, image IDs and output hashes with `models_evaluated=false`, `connected_to_coding_worker=false` and `automatic_coding_enabled=false`. An unsuccessful run never updates that pointer.

## Remaining readiness work

Eight local guard/validator tests passed. The actual pinned ripgrep and Gitleaks binaries passed their fixtures locally. The actual Promptfoo 0.126.0 CLI, installed in an isolated local prefix with lifecycle scripts disabled, accepted the valid fixture and rejected all three incorrect fixtures with exit code 100. The selected Docker image and container fixture checks still require the Fedora run; this preparation did not run Docker locally.

Tool startup and fixture tests are not coder qualification. Next qualify Serena and the needed language servers in a separate environment, versioned document/code retrieval, redacted dependency/static checks, and actual Qwen behavior on difficult held-out tasks. Connect approved tools to the trusted harness and verify they are invoked correctly. Independent repository tests and review remain required. Keep coding paused until the selected capability improvements, failure recovery and protected-content boundary tests pass. Aider/OpenHands, embedding/reranking, DSPy and alternative orchestration remain separate evaluations rather than automatic additions to this stage.

Primary sources:

- https://github.com/BurntSushi/ripgrep/releases/tag/16.0.0
- https://github.com/gitleaks/gitleaks/releases/tag/v8.30.1
- https://github.com/promptfoo/promptfoo/blob/0.126.0/Dockerfile
- https://www.promptfoo.dev/docs/providers/echo/
- https://www.promptfoo.dev/docs/usage/command-line/

## Fixed sampler follow-up

CODER-50 qualified Aider but both Qwen candidates passed only 2/10 groups. [CODER-51](SAMPLING_COMPARISON.md) reuses that image for one fixed publisher-style sampling comparison; its Fedora outcome remains pending. No broader worker is enabled.

## Existing-model reference

CODER-51 applied the requested sampler but its two candidates passed 2/10 and 4/10 groups; review rejected the patch and cleanup passed. [CODER-52](HERMES_REFERENCE.md) prepares one existing-Hermes candidate followed by serial Qwen review. Its Fedora outcome remains pending; it enables no coding worker.

## Application receipt correction

CODER-52 completed at 5/10 groups, review requested changes and owned cleanup passed. An actual-package offline audit separately reproduced a partial-edit reporting bug; the adapter now rejects Aider application errors and records actual changed files. All 109 local checks passed. Whether the saved Hermes attempt hit that bug still requires artifact inspection; no new inference is requested.

## Offline corrected-adapter qualification

The saved Hermes audit confirms requirements were present and all three edits were applied; the generated logic failed. [CODER-53](AIDER_APPLICATION_QUALIFICATION.md) qualifies the separate receipt correction using five offline containers in the existing image, with independent post-file checks. All 112 local checks passed; Fedora qualification remains pending. This step runs no model and enables no worker.

## Fixed-stage workflow experiment

CODER-53 passed all five corrected-application cases on Fedora without inference. [CODER-54](STAGED_RESERVATIONS.md) prepares three human-authored one-file Qwen stages with cumulative checks, no repairs and unchanged final acceptance. Docker scope probes and model results remain pending; coding stays paused.

## Corrected one-file Aider context

CODER-54 stopped during identity application without a graded candidate. Docker restricted writes, but the harness incorrectly labeled all three files editable to Aider. [CODER-55](AIDER_SCOPED_QUALIFICATION.md) aligns editable/read-only API context, CLI and mounts, rejects the entire mixed-scope response before writes, and combines seven offline cases with a separate kernel probe. All 127 local checks pass (115 pass/12 skips on plain host Python). Fedora acceptance is pending. No additional model call or worker enablement is requested; prior failures and both pauses remain.

## Offline rejection-fixture host validation

CODER-55 logged six Fedora fixture passes, then failed before the cross-scope case was reported. Local driver-level reproduction shows its expected rejection was incorrectly classified as an out-of-scope successful edit. The corrected driver accepts only the exact unchanged synthetic denial, independently hashes source bytes and still rejects real changes/author failures. All 130 local checks pass (115 pass/15 skips on plain host). The guarded CODER-55R retry remains offline, requires the prior saved error to match and preserves the original attempt. See [scope qualification](AIDER_SCOPED_QUALIFICATION.md).

## Qualified-scope workflow trial

CODER-55R passed both Fedora invocations: seven offline application cases and independent kernel scope verification, with no model evaluated. Reuse `aider-scoped-application.j_8yo95e/manifest.json`. [CODER-56](QUALIFIED_STAGES.md) prepares a separate fixed-budget model trial and binds that receipt instead of repeating qualified setup. All 134 local checks pass (119 pass/15 skips on plain host). Its actual model outcome remains pending; previous failed attempts remain recorded and coding workers stay paused.

## Review-guided identity repair

CODER-56 failed the identity check: validation was added but the ambiguous colon key remained. Its review rejected the patch and cleanup passed, although one inventory explanation was incorrect. [CODER-57](REVIEW_GUIDED_IDENTITY.md) binds that exact failed snapshot and review, reproduces the collision before model loading, then allows one keys-only repair completion with only the matching identity finding. It preserves prior attempts and explicitly separates identity repair from full-package readiness. All 147 local checks pass (132 pass/15 package skips on plain host). Actual Qwen/Fedora outcome remains pending; both workers remain paused.

## Expanded identity audit

CODER-57 passed its limited fixed checks, but the actual percent-substitution patch still collides for a literal `%3A` input. The original verifier missed that case; its identity inputs were identical across both sequences. [CODER-58](IDENTITY_AUDIT.md) binds and replays the saved patch against separate expanded edge/property checks, preserving the original results and requiring no model. All 156 local checks pass (141 pass/15 package skips on plain host). Actual Fedora replay is pending; the candidate and coding workers remain unqualified/paused.

## Fresh CSV task

CODER-58 completed on Fedora and confirmed that CODER-57's saved repair passed old fixed cases but failed expanded identity checks. [CODER-59](FRESH_CSV.md) prepares a different synthetic vendor CSV-parser task with a standard-library oracle, generated writer/reader round trips, separate malformed-grammar controls and sentinel mutations. Eighty generated development and eighty generated holdout inputs are disjoint; fixed negative/grammar controls repeat explicitly. First attempt, at most one development repair and fresh same-model review remain separately bounded. The editor/image/legacy verifier are unchanged. Local preflight: 170 checks, 155 passed and 15 package skips. Actual Qwen outcome is pending; no worker or production changes occur.

## Bounded CSV runtime and saved-candidate replay

CODER-59's first candidate exhausted Node's heap after looping on an unquoted newline; its incomplete report stopped repair/review and cleanup passed. [CODER-60](CSV_RUNTIME.md) adds separate offline runtime qualification and hash-bound replay without changing the frozen CODER-59 task, oracle or worker. Calls, output validation and serialization share a VM deadline, with a host deadline and the existing Docker boundary behind it. Typed failures distinguish timeouts, Node heap exhaustion, container OOM kills, startup errors and incomplete checks. This step neither creates another candidate nor enables workers. Fedora qualification passed in `csv-runtime.sg0rtljr`; all expected control outcomes and the saved-candidate timeout were observed, with no inference or production change.

## Fresh form-decoder task

[CODER-61](FRESH_FORM.md) reuses the exact qualified runtime/worker and editor receipts for a new synthetic percent/UTF-8 form-decoding contract. Python urllib decoding and encoder-generated ordered pairs provide independent expectations. Eight whole-contract groups, disjoint generated development/holdout records and sentinel mutations precede at most two author generations and one fresh same-model review. Runtime/incomplete/scope failures stop without retry; held-out failures are never fed back. Local validation: 204 tests, 189 passed and 15 pinned-package skips. The Qwen/Fedora trial failed as recorded below; both coding pauses and broader readiness gates remain open.

## Saved form/runtime/review audit

CODER-61 failed at 1/8 groups twice, then its review quoted the contract instead of source and was correctly rejected. Cleanup passed. Local inspection found missing TextDecoder in the VM, masked as invalid UTF-8 by the helper, plus a real raw-wire validation omission. [CODER-62](FORM_DIAGNOSIS.md) binds and replays the unchanged saved candidates in the original and separately API-exposed diagnostic contexts, with reference/capability/probe checks and no inference. The original worker, acceptance criteria, source and spent attempts remain unchanged. Local preflight: 214 tests, 199 passed and 15 package skips; exact Fedora saved-byte audit pending.

## Explicit runtime interface and exception observations

CODER-62 passed the exact Fedora audit: historical candidates reproduced 1/8, diagnostic API exposure yielded 7/8, and both remained rejected for raw-wire validation. [CODER-63](RECORD_RUNTIME.md) prepares a future-only runtime with validated capability metadata, an explicit supported/unavailable/prohibited API contract, and enum-only exception diagnostics. Known-valid failures are distinguished from expected rejection; error messages/stacks/values and hidden inputs are excluded from future feedback. TextDecoder remains unavailable, no host API is injected and no installed worker changes. Local preflight: 228 tests, 213 passed and 15 package skips. Actual Fedora component acceptance remains pending; no model is called and both coding pauses stay set.

## GitHub host regression checks

[Host CI](HOST_CI.md) adds a package-free GitHub-hosted test matrix, reviewed baseline-test inventory and exact named-skip policy, source/policy hashes and retained scoped receipts. It permits repo work away from Fedora without treating host checks as server, editor-image, model or production qualification. The initial inventory has 239 tests: local verification passed 224 with fifteen explicitly approved Aider-package skips. CODER-63 still awaits its actual Fedora result; both server coding pauses remain required.

## Fresh task with the qualified runtime contract

CODER-63 passed offline on Fedora; its exact receipt hash is recorded in [CODER-64](FRESH_ESCAPED.md). The new escaped-field task supplies explicit runtime capabilities before generation, independently checks disjoint generated records, permits one bounded development repair and requires fresh source-grounded review. Historical failures and sources are preserved. Actual model/Fedora results remain pending; coding workers stay paused.

## Review provenance and calibration controls

CODER-64 passed first-attempt development and holdout on Fedora, but the fresh review quoted the contract rather than source and its overall run failed. [CODER-65](REVIEW_AUDIT.md) prepares an exact saved-byte audit and a separate source-line/requirement-indexed protocol with known offline calibration controls. It makes no model call and preserves every historical verdict and validator. Actual reviewer accuracy and saved-byte Fedora acceptance remain pending; coding stays paused.

## Actual reviewer calibration

CODER-65 passed its exact saved-byte audit and offline citation fixtures on Fedora without inference. [CODER-66](REVIEW_MODEL.md) prepares five fresh-context actual Qwen reviews of the correct reference and known defects, with read-only helper context, fixed calls/tokens, source/requirement anchors and separate false-positive/negative/protocol metrics. Host fixtures are not model results; actual Fedora calibration remains pending, and even a bounded pass does not establish general review or prose accuracy. Both coding workers remain paused.
