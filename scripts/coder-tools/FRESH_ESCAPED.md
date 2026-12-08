# Fresh escaped-record evaluation — CODER-64

CODER-63 passed offline on Fedora in `record-runtime.3s6m8tqe`. Its owner-read root receipt SHA-256 is `d90476be752f098a7cc4963ff791b8565a02ee77fd9e1fe4e5cefd81d50741b7`; passed/component_qualified/owned_containers_cleaned are true, models_evaluated is false, and error/cleanup_error/guard_error are null. That is a component pass, not coding-model qualification. CODER-59/61 generated candidates remain rejected; prior pins, results and markers are untouched.

## Experiment

Use a new synthetic backslash-escaped field-record task, distinct from prior CSV, identity and form tasks. Empty input is one empty field. Comma or vertical-bar separates fields; declared escapes decode once, unknown/dangling escapes and raw CR/LF reject, while empty fields, duplicates, raw Unicode and other controls are preserved. Only `keys.mjs` is editable. The other two transport modules are read-only.

A host-only Python regular-expression token oracle and independently written encoder check the JavaScript reference. Eight whole-contract groups include type/grammar rejection, escapes, delimiter/default behavior, Unicode/controls, order/duplicates, generated round trips and fresh arrays. Eighty generated development and eighty generated holdout records use separate random seeds and split prefixes; actual input IDs must be disjoint. Fixed positive/negative grammar controls repeat explicitly. The unchanged qualified VM protocol supports the same array-return transport; only the host oracle class changes. A byte comparison requires the runtime verification transaction to remain identical to CODER-63. No host API is injected.

Before loading Qwen, require baseline failure, reference development/holdout passes and rejection of trim/empty-field sentinel mutations. Reference, oracle, test datasets, witnesses and seeds stay outside model/editor mounts and prompts. The model receives the public task and the actual validated runtime capability contract before its first generation. TextDecoder/TextEncoder remain unavailable; the contract states this explicitly.

Reuse the exact qualified Aider/scoped-image and navigation receipts and existing Qwen artifact/16-core launcher/publisher sampler. At most two author completions (3072 output tokens each), at most one development-feedback repair, then at most one fresh-context same-model review (1024 tokens). First-attempt and assisted results remain separate. Feedback contains only public requirements, failed group names and bounded unexpected exception categories; never witness values, counts, hidden inputs or raw exception text. Categories are observations, not verified causes. A runtime failure, incomplete report, no-op or scope violation stops without repair. Holdout failures never authorize another author generation. Review gets public contract/runtime metadata and final source only, with an exact source-bound quote required. A review cannot override failed host checks.

Acceptance requires complete development and holdout passes, grounded review approval, valid sampler/tool evidence, owned cleanup and final unchanged-evidence/source/secret/resource guards. This is one synthetic task, not a held-out repository/repeated-run/general coding pass. No production, application, ledger, installed runtime or active worker changes occur. Both coding pauses and CK-15/16/19 remain open.

## Exact component reuse

The runner requires the owner-supplied CODER-63 manifest hash, strict root field types, all eleven expected control outcomes/categories, validated capability frames, stopped runtime states, clean logs and matching qualified implementation bytes. It binds the referenced files and earlier CODER-62/61 evidence before use and rechecks at closure. It never reruns qualified component controls as installation work. Dataset-specific baseline/reference/mutation checks are new experiment controls.

Source pins include the new task, oracle, runtime adapter and runner. Existing record/form/CSV/editor/engine pins are preserved. The existing shared lock, source/secret gates, UID/GID 1001:1001, 40 GiB reserve and inspected isolated container profiles remain mandatory. One local model generation runs at a time; no image/model download or build is requested. Do not reset any prior attempt marker.

From a verified checkout of this reviewed commit:

```bash
python3 -B -u scripts/coder-tools/qualify_fresh_escaped.py \
  --base "$HOME/llm-benchmark.r4fQz399" \
  --tool-receipt "$HOME/llm-benchmark.r4fQz399/coder-tools/aider-adapter.6b8dgez6/tool-receipt.json" \
  --application-receipt "$HOME/llm-benchmark.r4fQz399/coder-tools/aider-scoped-application.j_8yo95e/manifest.json" \
  --prior-receipt "$HOME/llm-benchmark.r4fQz399/coder-tools/adversarial-model-tools.twxbspgf/manifest.json" \
  --runtime-receipt "$HOME/llm-benchmark.r4fQz399/coder-tools/record-runtime.3s6m8tqe/manifest.json"
```

Use user unit `bmc-coder-fresh-escaped-64.service`, with a 45-minute start deadline. `coder-tools/coder-64-once/attempt.json` retains the evidence path; inspect it instead of restarting after interruption. Evidence is `coder-tools/fresh-escaped.*/manifest.json`, per-author requests/responses/effective sampler, patches, capability/host results, holdout result if reached, review and cleanup status. An error or failed model result consumes this declared attempt and does not justify an unbudgeted retry.

## Validation scope

Seventeen new host tests exercise native reference/oracle/negative mutations, exact qualified transaction reuse, public source bounds, author/repair/holdout/review ordering, runtime/no-op/scope/incomplete-report stops, strict grounded review transport, component hash/outcome/category/state/profile/source rejection, durable attempt markers and cleanup invalidation. Local and GitHub-hosted tests do not exercise the Fedora Docker lifecycle or evaluate the model. Actual CODER-64 model/Fedora qualification remains pending until the separately run service produces its receipt.
