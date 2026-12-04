# Explicit runtime contract and bounded exception evidence — CODER-63

CODER-62 passed its exact Fedora audit at `form-diagnosis.x5o9ysoe`: both saved CODER-61 candidates scored 1/8 in the historical context and 7/8 with diagnostic TextDecoder exposure. They remain rejected for raw-wire validation. No source or installed runtime changed. The next engineering correction is to state the supported runtime interface and retain useful exception observations before another model evaluation.

CODER-63 is a **new future-only component**, not an upgrade of any installed worker. Its VM still starts with an empty context; TextDecoder/TextEncoder and other listed Node/Web APIs remain unavailable. No host APIs are injected. Historical workers, tasks, oracles, editor code, pins, reports and spent markers remain unchanged. No model is called, no candidate is repaired and no application/production/ledger state changes.

## Profile before candidate execution

The trusted worker emits a bounded capability frame before candidate module loading. `bmc-record-ecmascript-v1` declares a supported ECMAScript built-in set, selected unavailable Node/Web APIs and prohibited APIs that may still exist as language globals. Availability does not grant permission: eval, Function, globalThis, WebAssembly and console remain prohibited. Code generation for strings and wasm remains disabled. The supported interface is explicit rather than a claim that the listed names exhaust every language global.

The host requires the exact profile ID, name/type inventory and native URI/typed-array self-check, rejecting missing, extra, widened or inconsistent capabilities before issuing parser operations. Candidate module failures retain a validated profile where available, with a static initialization-failure result. They do not publish arbitrary startup exception text. `public_contract(frame)` exports only static profile text after validation, including the explicit statement that TextDecoder/TextEncoder are not provided and URI-decoding primitives are available. The qualification scans this actual text through the existing source/secret gate.

## Observations without exception text

Within the existing 250 ms operation deadline, snapshot intrinsic error prototypes and classifier functions **before** loading candidate code. Classify thrown values into a fixed enum: Error, TypeError, RangeError, ReferenceError, URIError, SyntaxError, EvalError or NonError. Never read name/message/stack/cause, stringify a thrown value or emit its arbitrary text. Bound prototype traversal. Spoofed names and throwing getters do not select the label; classifier loops remain timeouts, not successful validation rejections. Null-prototype error records and captured serialization helpers prevent inherited serialization hooks from expanding exception output.

An enum is still an observation of candidate-controlled behavior, **not verified root-cause evidence**. A candidate can deliberately throw a native error or imitate a prototype. Do not infer that an API is missing merely from an error label. Capability facts come from the trusted pre-candidate frame; input/output correctness still comes from the independent host oracle.

The host verifier distinguishes exceptions from known-valid operations from expected invalid-input rejection. Complete reports retain both sets of observed categories; future public feedback exports only unexpected categories, static public requirements and failed group names. It exports no exception messages, stacks, input values, witness data, counts or seeds. `feedback_text` formats the result as bounded plaintext; its actual output also passes the source/secret gate. A runtime error, incomplete report or already-passing report cannot authorize feedback repair. Reference validation errors must not be described as coding defects.

Full private synthetic test artifacts still retain their usual inputs/results and trusted fixture source. The deliberate exception canary appears in those source fixtures for reproducibility, but not in exception protocol output, runtime logs, host error observations or exported feedback. This is exception-output redaction, not a claim that the synthetic fixture literal is absent from every stored file.

## Offline qualification and limits

Bind the completed CODER-62 audit's six result profiles, source hashes, probe logs, historical implementation and original CODER-61 evidence. Recheck those hashes after the run; do not replay completed model trials or reset their markers. Reuse its original development dataset for component controls, explicitly as known test data rather than new model/holdout evidence.

Run eleven trusted synthetic controls: reference, baseline, direct missing API, masked error, spoofed error name, throwing error-field getters, object and primitive throws, startup error, parser loop and classifier-proxy loop. Require normal reference correctness, ordinary failed behavioral controls, the expected bounded category sets, explicit startup/timeout stops, redaction and sanitized feedback. A passing component does not accept any generated candidate or qualify a coding model. Root `passed` also requires cleanup, unchanged evidence and final guards; `component_qualified` alone does not override a failed root receipt.

Docker remains the boundary: inspected non-root/network-none/read-only-root containers, two CPUs, 512 MiB/no swap, 128 MiB Node old space, 250 ms synchronous calls, two-second host replies, bounded startup/frames and owned stop/cleanup. Both coding pauses, shared lock, 40 GiB reserve, source/secret checks and new source pins remain mandatory. No downloads/builds, production mounts, installed configuration changes or active worker connection occur.

Create and retain `coder-tools/coder-63-once`. Evidence goes to `coder-tools/record-runtime.*/manifest.json`, per-control capability/behavior/state/log artifacts, scanned public contract/feedback and prior-audit bindings. From a verified reviewed checkout:

```bash
python3 -B -u scripts/coder-tools/qualify_record_runtime.py \
  --base "$HOME/llm-benchmark.r4fQz399" \
  --audit-receipt "$HOME/llm-benchmark.r4fQz399/coder-tools/form-diagnosis.x5o9ysoe/manifest.json"
```

Use user unit `bmc-coder-record-runtime-63.service`, with a 15-minute start deadline. Actual Fedora component qualification remains pending. Local validation: 228 tests ran, 213 passed and 15 pinned-package checks skipped. Fourteen new checks execute native worker/profile/exception/redaction controls, reject capability and protocol tampering, enforce source-line bounds and safe feedback, preserve startup metadata/state, bind prior evidence, stop duplicate attempts and invalidate on cleanup failure. Docker lifecycle tests use controlled fixtures locally. Neither CODER-63 nor the preceding diagnostic closes CK-15/16/19 or enables broad coding.
