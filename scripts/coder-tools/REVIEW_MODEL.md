# Actual source-indexed reviewer calibration — CODER-66

CODER-65 passed offline on Fedora in `review-audit.fmmcbafk`. The owner read its root receipt: SHA-256 `61f5f8a070ebbf873feb4e2691ea8c40ae85b9ab24a2ece07c8a8f5c599e65e9`; passed/protocol_qualified_offline true, models_evaluated/model_qualified false, containers_created zero, error/guard_error null. All five trusted transport controls passed and rejected wrong verdicts. Reuse that result rather than rerun the audit.

CODER-64's generated candidate passed development and holdout without repair, but its reviewer misread the contract and quoted instructions instead of code. Its failed overall result and spent budget remain unchanged. CODER-66 tests the actual Qwen reviewer with a **new, separate fixed budget**, using the frozen CODER-65 requirements, protocol and known calibration rubric.

## Fixed experiment

- Five cases: one correct reference and four known mutations (unknown escape accepted, empty fields dropped, values trimmed, raw newlines accepted). These are declared known calibration cases, not held-out tasks, independent replications or general reviewer evidence.
- Exactly one completion per case; at most five calls total, 1024 output tokens each. No authors, edits, repair, response correction or automatic retry. Protocol-invalid model responses are recorded as invalid and grading continues with the next case. Transport, source, sampler, resource or authority failures stop the attempt. The durable attempt is never reset.
- Every request has fresh system/user messages and cache_prompt=false. No previous answers, observed grades, test feedback or expected verdict/line IDs are sent to the model. Case labels and rubric stay in private host artifacts. Source lines and requirements receive IDs; the host reconstructs exact candidate quotations.
- Each request also supplies the exact read-only delimiter helper and caller. These are source-gated alongside the candidate; they are outside the candidate line-ID set and cannot be used as substituted citations. This prevents grading a reviewer on an unnecessarily missing dependency. The original CODER-65 protocol, old review packets and validators stay frozen.
- Validate each response against the bound source hash and protocol. Grade disposition, requirement IDs and relevant mutation line using the known rubric. Record protocol validity, false positives, false negatives and protocol-valid rubric failures separately. An invalid reply is neither a correct verdict nor silently counted as a true/false defect finding.
- Temperature 0, seed 1, top-p 1, top-k 20, repeat penalty 1 and explicitly neutral additional filters, using the pinned engine. Require actual completed-slot sampling parameters, sampler chain and 1024-token budget after each completion. This is a fixed new profile, not a claim that sampling fixes reasoning.

A citation can be real while its explanation is false. Matching a known verdict and anchor does not verify every prose claim. `reviewer_qualified=false` and `comment_accuracy_verified=false` remain explicit even if this bounded calibration passes. Later held-out examples, repeated runs, prose assessment and repository work remain necessary. A failed calibration must not be repaired by weakening its rubric or rerunning the spent trial. Neither old nor new review can override failed independent code tests.

## Reused evidence and isolation

Require the exact owner-supplied CODER-65 hash and strict status/types, all five offline control records, bound messages/schema and original CODER-64 trial/source/review evidence. Compare the exported packet/schema with current pinned protocol bytes; recheck prior artifacts before model loading, between cases and at closure. Source pins cover the new runner and retain the full historical pin chain.

Use the existing Qwen artifact/hash and inspected 16-physical-core, one-slot launcher. No model/image download or build, Aider invocation, candidate execution, repository/application/ledger/production change, installed service upgrade or coding-worker enablement occurs. Reuse existing Gitleaks/source gates and network-none/read-only/drop-capability containers; only the owned HTTP client shares the owned engine's private namespace. Preserve both pauses, shared lock, UID/GID 1001:1001 and 40 GiB reserve. One model request is active at a time. The outer unit deadline is 90 minutes, each HTTP reply is bounded at 620 seconds, and the existing bounded launcher/cleanup guards remain active.

From the verified reviewed checkout:

```bash
python3 -B -u scripts/coder-tools/qualify_review_model.py \
  --base "$HOME/llm-benchmark.r4fQz399" \
  --component-receipt "$HOME/llm-benchmark.r4fQz399/coder-tools/review-audit.fmmcbafk/manifest.json"
```

Use user unit `bmc-coder-review-model-66.service`. Evidence goes to `coder-tools/review-model.*/manifest.json`, guarded by `coder-tools/coder-66-once/attempt.json`. Preserve all requests, responses, effective samplers, host grades, case counts and cleanup/guard fields. Root passed requires all five known rubric results, confirmed model execution, cleanup and final guards; partial or protocol-only completion is not acceptance. The existing session's maximum guard and outer unit jointly bound lifecycle; a timeout remains a failed interrupted attempt.

## Host verification

Twelve new tests exercise per-case grading and invalid replies, measured sampler constraints, exact offline receipt/original-trial bindings, schema/context/source bounds, fresh request construction, absence of expected verdicts from packets, five-call/no-retry limits, preparation/transport/cleanup/guard failures, durable attempts and historical pin preservation. Tests use trusted synthetic response fixtures, never model intelligence. Actual Fedora/model calibration remains pending. Both coding pauses and CK-15/16/19 remain open.
