# Saved review audit and source-indexed protocol — CODER-65

CODER-64's first candidate passed development and holdout without repair. Its fresh Qwen review returned valid JSON but quoted the public instructions rather than source; the legacy validator correctly rejected it. The owner supplied the saved patch and verified that the reviewer received the exact final source. That patch handles both delimiters, n/r/t escapes, the chosen delimiter and literal backslash; it rejects unknown/trailing escapes and invalid delimiter values. The review's first claim directly contradicts the task contract. Other allegations are contradicted by the visible branches and the recorded passing controls. This is a bounded author success and failed review, not a general model pass.

Preserve CODER-64's failed overall result and spent marker. Its root receipt is `coder-tools/fresh-escaped.eoogegyv/manifest.json`, SHA-256 `76ab5f76ba463728f93506bb6ba949abf3ed10fea1588bc9fa0b2819798e27ce`. It records first-attempt development true, repair false, models evaluated true, owned cleanup true and no cleanup/guard error. No additional author or reviewer call is authorized by this audit.

## What this step does

1. Bind the exact owner-supplied receipt hash, root types/status and saved artifact hashes. Confirm one successful development attempt and successful holdout, unchanged read-only modules, the exact frozen public-contract/source review messages and a valid-shaped review whose quote belongs to the contract rather than candidate code. Do not execute or modify the generated source, replay completed tests, alter its verdict, or call a model. This proves the saved provenance failure; it does not prove every possible correctness property or automatically validate/reject each prose allegation.
2. Prepare a separate future protocol. Give each candidate line a stable ID and SHA-256 snapshot; give each public requirement an ID. A finding returns requirement_id, line_id and bounded comment. The host reconstructs the exact source line as its quote. A model cannot insert a public-contract quote into the quote field because that field is not accepted from the model. Unknown IDs, source changes, arbitrary fields, duplicates, oversized output and disposition/findings mismatch reject. Approvals require zero findings; needs_changes requires at least one.
3. Exercise five **trusted offline transport fixtures**, not model responses: a correct reference and deliberate unknown-escape, empty-field, trimming and raw-newline mutations. The declared rubric requires the relevant requirement and mutation line. Incorrect approvals, false positives, wrong requirement IDs and wrong lines fail the rubric even when their protocol shape/provenance is valid. The strict known-mutation rubric is not a general semantic oracle for arbitrary code.

Citation provenance and finding truth are different properties. A line may be genuinely present yet irrelevant, and a comment can still be false. This protocol prevents invented source quotes and makes claim checking more concrete; it does not establish that the reviewer understands code. Source comments remain untrusted data, not requirements. The public packet contains only the requirement inventory, source digest and source lines, without hidden test inputs, expected calibration verdicts, old reviewer output or test feedback.

A future, separately budgeted actual-model calibration must grade both correct and defective code, count false positives/negatives and verify requirement/line relevance. It must preserve this offline result separately, use schema-constrained replies, retain first responses and stop at its declared budget. It must not silently retry CODER-64 or weaken/replace its frozen exact-quote validator. Neither the old nor new review can override failed independent host checks.

## Running the offline audit

From the verified reviewed checkout:

```bash
python3 -B -u scripts/coder-tools/qualify_review_audit.py \
  --base "$HOME/llm-benchmark.r4fQz399" \
  --trial-receipt "$HOME/llm-benchmark.r4fQz399/coder-tools/fresh-escaped.eoogegyv/manifest.json"
```

Use user unit `bmc-coder-review-audit-65.service`, with a five-minute start deadline. Require both existing coding pauses, shared lock, disk reserve and the new/historical source pins. The command creates `coder-tools/coder-65-once/attempt.json` and evidence in `coder-tools/review-audit.*/manifest.json`, with a hash binding, bounded future packet/schema and offline-fixture results. It rechecks the prior evidence and guards at closure. Do not reset markers. No inference, Docker/container creation, model/image download/build, installed runtime upgrade, application/ledger/production change or worker enablement occurs.

Actual saved-byte Fedora acceptance remains pending. Eleven new host tests cover exact source reconstruction, schema IDs/limits, untrusted-source separation, invalid citations and outputs, false approvals/positives/wrong anchors, exact saved trial/request/response binding, changed controls/types/source rejection, durable markers and final guard invalidation. Host tests use controlled saved-receipt fixtures; they do not possess or inspect Fedora's actual files and do not qualify the reviewer. Both pauses and CK-15/16/19 remain open.
