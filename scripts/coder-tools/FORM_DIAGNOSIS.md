# Saved form-decoder diagnosis — CODER-62

CODER-61's two candidates each passed only validation (1/8 groups), with normal `stop` completions of 638 and 1260 output tokens. The second edit changed segment iteration without correcting the central failure. Review used 253 output tokens, returned `needs_changes`, and quoted 139 characters from the public contract instead of candidate source. Its shape/lengths were valid, but source binding correctly rejected it. Cleanup was true and cleanup/guard errors absent. Preserve this failed trial and its spent budget.

Local inspection found a runtime-contract issue: an empty Node VM context does not expose `TextDecoder`, although the candidates rely on it. Their catch block disguises the resulting missing-API error as invalid UTF-8. The public contract did not enumerate available VM globals, and the protocol concealed parser exception details. Future runtime contracts and error evidence need to make these distinctions explicit. This does not make the saved code correct: both candidates also omit the declared printable-ASCII wire check.

## Audit the saved bytes without inference

Require the failed `fresh-form.h4u2dly4/manifest.json`, bind both three-file source snapshots and development reports, author/review responses, original development data and historical harness to their recorded hashes, and independently reconstruct the dataset. Require the observed two validation-only scores and quote-from-contract rejection. Recheck these bound original artifacts before each replay and after cleanup. Do not modify the original tree or any marker, candidate source, prompt, review or acceptance result.

Run the existing form reference and both saved candidates under the unchanged qualified worker first. Then repeat the same source bytes and development dataset under a **separate diagnostic worker** whose one API difference is explicit `node:util` TextDecoder exposure. This counterfactual does not upgrade the default runtime, installed services or coding worker and is not a security or model qualification. Preserve every execution limit, owned cleanup, source/secret gate and Docker boundary. Model weights are not loaded and no editor/author/reviewer is called.

The diagnostic worker reports capabilities from an empty and exposed VM and the controlled missing-API `ReferenceError`. After the normal verifier finishes, trusted bounded probes check `=`, first-equals splitting, duplicate ordering, valid/invalid UTF-8, empty-segment rejection and raw LF/NUL/non-ASCII rejection. Probe inputs/results never reach a model. Expected diagnostic pattern: references pass 8/8 in both profiles; saved candidates reproduce 1/8 in the original and 7/8 in the API-exposed profile, still failing validation. A mismatch stops diagnostic acceptance and retains its artifacts.

The reference and probe results distinguish observed facts from the saved review's unsupported claims. The public specification requires empty-segment rejection; `a=1&&b=2` is invalid. With its dependency available, the supplied helper handles empty names/values, splits at the first equals and decodes the complete accumulated byte array. The candidate still accepts raw controls and can truncate raw non-ASCII characters into byte values. A validation-only negative-case pass in the original context does not establish intentional or complete validation; a uniformly throwing fixture passes that group too. Full independent acceptance has always required all eight groups.

## Interpretation and execution

All saved model results remain failed. `candidate_accepted=false`, `candidate_modified=false`, `models_evaluated=false` and both worker-enable flags remain false. Diagnostic success means the expected control/capability/counterfactual observations were verified, not that a source was repaired or another author passed. It cannot close CK-15/16/19. Both pauses, shared lock, disk reserve, hashes and cleanup remain mandatory. No download/build, real-repository mount, owner-ledger update or production change occurs.

Create and retain `coder-tools/coder-62-once` for this new offline attempt. Evidence goes to `coder-tools/form-diagnosis.*/manifest.json`, with original/counterfactual reports, source hashes, states, logs, capabilities/probes, saved-review findings and original-evidence bindings. Use user unit `bmc-coder-form-diagnosis-62.service`, with a 15-minute start deadline:

```bash
python3 -B -u scripts/coder-tools/qualify_form_diagnosis.py \
  --base "$HOME/llm-benchmark.r4fQz399" \
  --failed-receipt "$HOME/llm-benchmark.r4fQz399/coder-tools/fresh-form.h4u2dly4/manifest.json"
```

Local validation: 214 tests ran, 199 passed and 15 pinned-package checks skipped. Ten new checks execute trusted behavioral reproductions and the actual worker/diagnostic recipe, verify capabilities and probe/reference truth, distinguish negative-only scores from acceptance, bind source/report/oracle/review provenance, reject tampering, enforce duplicate prevention and stop on control/cleanup failures. A trusted local reproduction moves from 1/8 to 7/8 with the API exposed; **the exact saved-byte Fedora replay remains pending**. Local Docker lifecycle tests use controlled fixtures. Original task/oracle/runtime/editor source files and pins remain unchanged.

## Actual Fedora result — audit completed

The owner supplied the completed CODER-62 log at pin `065329fe2508667c53d9aa5f9951a48b753fa209`, evidence `coder-tools/form-diagnosis.x5o9ysoe/manifest.json`. The pinned audit passed, confirming both reference profiles and the required 1/8 historical versus 7/8 diagnostic score patterns for both exact unchanged saved sources, plus capability/probe truth. The candidates remain rejected; TextDecoder exposure was diagnostic only and no model ran or source/installed runtime changed. Preserve this completed audit and its marker. [CODER-63](RECORD_RUNTIME.md) prepares explicit future capability contracts and bounded exception observations without changing historical acceptance.
