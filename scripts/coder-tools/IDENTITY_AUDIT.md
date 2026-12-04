# Expanded saved-patch identity audit — CODER-58 (no inference)

## Why the recorded pass is insufficient

CODER-57's saved repair replaces every colon with `%3A`, then concatenates the two strings with a colon. It still collides for the valid pairs `('a:b', 'c')` and `('a%3Ab', 'c')`: both produce `a%3Ab:c`. The literal escape sequence was absent from the original fixed identity cases. Those same cases ran in both development and alternate sequences; the seed changes did not add new identity inputs. The local trusted-mutation reconstruction reproduces the missed collision.

Preserve CODER-57's actual `passed=true` / `identity_repair_passed=true` receipt as historical limited-test evidence, together with `full_package_passed=false`, both cleanup flags and normal 431-token author completion. Do not overwrite its results or reset any model budget. The original identity verifier was inadequate as a standalone acceptance gate. The saved candidate remains incorrect under the public distinct-tuple contract; no worker or deployment is qualified.

## Separate diagnostic

CODER-58 adds a new host-side diagnostic without changing the frozen benchmark, original verifier, protocol worker, adapter, previous trial or recorded receipts. It loads the exact successful CODER-57 receipt, validates its marker and nested CODER-56 lineage, revalidates the qualified component, and binds all consumed sources, model/application artifacts and original host results to their hashes. The tuple/list representation of serialized sequence lineage is normalized for comparison; no sequence identities are used as model input because there is no model call.

Replay the reference, defective original and saved repair through the unchanged isolated Node protocol. For each, run the historical fixed keys group followed by the separate expanded audit. The reference must pass both, the original must fail both, and the saved repair must reproduce its historical fixed-case pass. Expanded saved-candidate success/failure is then reported separately from successful completion of the audit.

Expanded checks cover literal escape aliases, delimiter boundaries, Unicode and non-normalization, meaningful whitespace/case, invalid inputs, repeated-call stability and bounded generated compositions. Compare JavaScript UTF-16 identities faithfully, including lone surrogates; do not confuse Python booleans with numbers or two representations of the same JavaScript string. The audit uses under 1,000 generated/listed input pairs and the existing protocol. It records explicit collision witnesses. Two distinct valid encoding controls (JSON tuples and length-prefixed strings) pass; lossy percent substitution, trimming, casefolding, normalization, constant keys and URI encoding that rejects valid lone-surrogate strings fail.

These are finite post-generation checks targeted after discovering a defect, not a proof of injectivity, an untouched model task or whole-package acceptance. Stop treating the old fixed group alone as identity qualification. Use independent edge/mutation/property coverage in later fresh tasks before broad readiness.

## Isolation and outputs

No model weights are read or loaded. No inference, model/image downloads/builds, dependency installation, worker integration, application push or deployment occurs. Both pauses, the shared worker lock and 40 GiB reserve stay required. Source/version/secret gates remain active. Candidate code runs only in inspected non-root, network-none, read-only-root Node containers with 2 CPUs, 512 MiB/no swap and only the candidate plus protocol worker mounted read-only. Host assertions and audit cases stay outside those containers. The Docker boundary remains necessary; the Node VM is not a security sandbox.

Evidence is `coder-tools/identity-audit.*/manifest.json` plus per-source `identity-audit.json` files. Inspect `completed`, `audit_controls_passed`, `candidate_identity_passed`, `models_evaluated=false`, runtime exits and owned cleanup. CLI exit 0 / `CODER-58 COMPLETE` means the diagnostic ran correctly. It must print explicitly whether the saved patch passed or failed expanded checks; completion does not approve the patch. Missing/changed receipts, protocol errors, wrong controls or incomplete cleanup produce an incomplete audit and nonzero exit.

## Run once

Use the pinned `bmc-coder-identity-audit-58.service` job:

```bash
python3 -B -u scripts/coder-tools/qualify_identity_audit.py \
  --base "$HOME/llm-benchmark.r4fQz399" \
  --repair-receipt "$HOME/llm-benchmark.r4fQz399/coder-tools/review-guided-identity.1916kzmx/manifest.json"
```

Local validation: 156 checks pass with pinned Aider; plain host Python passes 141 and skips 15 package checks. Nine new tests execute trusted reference/mutant controls through the unchanged Node worker, expose the historical false acceptance, check alternate valid encoding and JavaScript identity semantics, verify bounded cases and artifact/marker tamper rejection, preserve original bytes and distinguish audit completion from candidate failure without starting a model. Actual Fedora replay remains pending. Both coding pauses and CK-16/19 remain open.
