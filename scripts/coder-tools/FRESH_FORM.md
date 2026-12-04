# Fresh form-decoder evaluation — CODER-61

CODER-60 qualified the bounded runtime on Fedora and rejected CODER-59's unchanged parser. Preserve those results and both spent attempt markers. CODER-61 uses a different synthetic wire-form decoding task to measure transfer to another bounded specification. It is fresh within this evaluation history, not a claim about training-data exposure, difficult repository work or general coding readiness.

## Contract and independent oracle

Only `keys.mjs` is editable. Its fixed transport export is `parseRecord(text, delimiter='&')`; the other two synthetic modules provide the read-only delimiter predicate and caller. The task accepts printable-ASCII wire text, splits at the selected literal separator and the first literal equals, decodes plus/percent UTF-8 exactly once, preserves duplicate names/order/empty values/decoded Unicode and controls, and returns fresh alternating name/value arrays. Invalid types, raw controls/non-ASCII, malformed segments/escapes and invalid UTF-8 reject. Both `&` and `;` are supported; encoded separators remain data.

The host uses Python `urllib.parse.parse_qsl` with blank values retained, strict segment parsing and strict UTF-8, plus explicit printable-wire and percent-grammar checks for requirements the library otherwise accepts more leniently. `quote_plus` independently renders generated ordered pair sequences, whose original flattened values are known before decoding. The JavaScript reference uses native URI decoding; its source never reaches model context.

Generate and save 80 development and 80 holdout valid records before inference, with distinct random seeds and disjoint input hashes. Fixed grammar/negative controls intentionally repeat across splits and are disclosed as repeated controls. Eight groups cover basic pairs, percent/plus behavior, delimiters, validation, Unicode/control preservation, duplicate order, generated round trips and fresh arrays. Native tests reject plus-loss, double-decode, duplicate-overwrite, raw-Unicode and trimming mutations. Baseline failure, reference development/holdout success and plus/duplicate sentinel failures must complete before loading Qwen.

## Reuse completed setup

Require the exact successful CODER-60 receipt at `coder-tools/csv-runtime.sg0rtljr/manifest.json`. Verify its seven result/state artifacts, frozen worker/driver/oracle implementation and original failed-evidence binding. Recheck those hashes after evaluation. Do not rerun its offline controls, model download, tool installation or Aider scope qualification. Retain the exact CODER-50 image/tool receipt, CODER-55R scope receipt and existing navigation receipt as bound components.

The Node worker, protocol, deadlines, ownership checks and Docker restrictions remain unchanged. `form_runtime.py` binds the new host verifier using a byte-identical copy of CODER-60's verification transaction; preflight explicitly rejects divergence of that method. This is a new oracle binding, tested with native Node fixtures and controlled host/Docker lifecycle fixtures. It does not retroactively change the qualified CSV component, its failed candidate or the older task/oracle pins. The VM is not a security sandbox; the existing inspected non-root, network-none, read-only-root, two-CPU/512 MiB/no-swap container remains mandatory, with 128 MiB Node old space, 250 ms synchronous calls and two-second host replies.

## Fixed model workflow

Reuse existing Qwen Q8_0 weights and checksum, 16 physical cores, 48 GiB/no swap, 8192 context, the explicit `qwen-publisher-v1` sampler and at most 3072 output tokens per author. Allow one initial completion and at most one development-feedback repair, only after a normally completed behavioral report. Feedback contains failed group names and static public requirements, never host cases, expected values, seeds or source. A no-op, scope/application error, runtime failure or incomplete report stops without another generation. Preserve the actual attempted runtime result and candidate patch even when checks are incomplete.

Run holdout only after all development groups pass. A holdout failure never authorizes another repair. Permit at most one fresh same-Qwen schema-constrained review with no test feedback or author history, temperature 0 and 1024 output tokens. Source quotation checks do not establish that reviewer reasoning is correct; approval cannot override failed host checks. Record initial success, assisted repair, holdout, review, model usage and cleanup separately. Final pass requires all groups on both splits, review approval, model evidence and guards/cleanup. One bounded synthetic pass cannot close CK-15/16/19 or erase the earlier difficult-task failures.

Create `coder-tools/coder-61-once` atomically under the shared worker lock, retain it after every outcome, and require both existing coding pauses and the 40 GiB reserve throughout. Evidence goes to `coder-tools/fresh-form.*/`, including frozen datasets, source/secret receipts, candidate patches/reports/states, author/review requests/responses, effective sampling and final manifest. No real application checkout, owner task, production service or database changes. No downloads/builds or worker enablement. Preserve CODER-59/60 unchanged.

From a verified checkout of the reviewed pin:

```bash
python3 -B -u scripts/coder-tools/qualify_fresh_form.py \
  --base "$HOME/llm-benchmark.r4fQz399" \
  --tool-receipt "$HOME/llm-benchmark.r4fQz399/coder-tools/aider-adapter.6b8dgez6/tool-receipt.json" \
  --application-receipt "$HOME/llm-benchmark.r4fQz399/coder-tools/aider-scoped-application.j_8yo95e/manifest.json" \
  --prior-receipt "$HOME/llm-benchmark.r4fQz399/coder-tools/adversarial-model-tools.twxbspgf/manifest.json" \
  --runtime-receipt "$HOME/llm-benchmark.r4fQz399/coder-tools/csv-runtime.sg0rtljr/manifest.json"
```

Use persistent user unit `bmc-coder-fresh-form-61.service` with a 65-minute start deadline. Reconnect through its journal; never reset the attempt marker to retry. The actual Qwen/Fedora failure is recorded below. Local validation: 204 tests ran, 189 passed and 15 pinned-package checks skipped because Aider is absent locally. Nineteen new checks exercise actual trusted Node/urllib reference and mutants, oracle agreement, disjoint inputs, exact runtime transaction identity, scope/feedback/holdout/report boundaries, runtime failure retention, receipt/pin integrity, schema/transport handling, cleanup and duplicate prevention. Docker/model integration tests use fixtures locally.

## Actual Fedora result — failed; artifact diagnosis

CODER-61 ran pin `7bc8a7e106fa7f215e4779df9eb4affb81ed3df9` in `fresh-form.h4u2dly4`. All baseline/reference/mutation controls behaved as required. Both candidates passed only validation (1/8 groups); the repair was used and candidate holdout checks did not run. Both normal author completions were applied (638 and 1260 output tokens). Review returned a structurally complete needs_changes response (253 tokens) but quoted the public contract instead of candidate code, so source binding rejected it. Owned cleanup was true and no cleanup/guard error occurred. The fixed trial remains failed.

Both candidates use TextDecoder, which local matching-VM inspection shows is unavailable. Their catch block masks the missing API as invalid UTF-8. The code also omits the printable-ASCII wire check. A trusted local reproduction changes from 1/8 to 7/8 under diagnostic-only TextDecoder exposure, still failing validation. Several saved review claims conflict with the specification or code. [CODER-62](FORM_DIAGNOSIS.md) prepares a hash-bound offline audit of the actual saved bytes, profiles, reports and review; no model calls or candidate edits occur. Preserve CODER-61 and its marker. Future contracts need an explicit runtime capability inventory and useful sanitized exception evidence; do not reinterpret this diagnosis as candidate acceptance.
