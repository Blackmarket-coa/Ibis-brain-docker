# CODER-113: cached 30B source-prediction comparison

The real CODER-112 Next run completed two reports but neither satisfied the existing source-grounding protocol. This trial measures the already-cached Qwen3-Coder-30B-A3B-Instruct Q8_0 baseline on the same two disclosed cases. It does not repair source, retry Next, or promote either model.

The sealed comparator is `coder-tools/mobile-source-diagnosis-fixed.94ehqmg7/manifest.json`, SHA-256 `43106af2230b387d2b8629113e1d60f9faf5f54251651d327df6572fbb1fc1f8`. Its source lineage, profile, both exact source bundles, parse results, observed execution results, original requests, usage records and invalid raw reports are checked before inference and during finalization. Its original failed grade remains unchanged.

## Controlled comparison

- Reuse the unchanged `mobile_source_diagnosis` report protocol, numbered source, questions, validation and `request_once` implementation. The new run has its own profile-derived snapshot IDs; source and questions are unchanged.
- One fresh-context completion per case, two maximum; no report retry or source edits. Only `report_source_predictions` is offered.
- Same 768 output-token limit, 8192 context, temperature 1, top-p .95, top-k 40, seed 1, verified effective sampling and actual usage checks.
- Same pinned llama.cpp/Node images, 16 physical-core engine policy, 96 GiB model container, one slot, batch/ubatch 128. The model mount changes from Next shards to the cached baseline file.
- Cached `models/Qwen3-Coder-30B-A3B-Instruct-Q8_0.gguf` must match the existing baseline pin `4ff1cff607804037bf6d2168249c570baa4e1621292b159c0e06591e0d7c3066`. Hashing uses the existing guarded file reader. File identity remains guarded through finalization. No model or image download/build is performed.
- Run the same hidden execution observations for the two cases before model startup. No oracle values, saved reports or comparison metrics enter the model packet.
- Preserve both pause flags, the shared worker lock, all prior once markers and protected services. New marker: `coder-tools/coder-113-once`. Evidence prefix: `mobile-source-baseline.`

`comparison_completed` means both new reports were received and the execution controls, cleanup and final guards completed. `passed` additionally requires both reports to satisfy citations and match all expected fields. An invalid or wrong report still fails under the unchanged rubric. The receipt includes sealed Next metrics and current baseline metrics separately.

Even a pass is limited to two disclosed source-behavior cases. This baseline previously failed reviewer calibration; it is not assumed better. General reviewer, coding, prose-truth and unseen-task qualification remain false. No worker connection, deployment, production or owner-task change is authorized by this trial.

## Validation

Run `python3 -B -m unittest discover -s scripts/model-lab -p 'test_mobile_source*.py' -q` from the pinned checkout. This includes the existing CODER-111/112 protocol/startup checks and new baseline digest, sealed comparator, direct readiness, timeout/engine-exit and combined startup/oracle/transport checks. Tests use trusted fixture source and mocked model transport; they do not claim actual baseline prediction performance. A changed model after correct reports must still block finalization.

Run the actual Fedora job once with `python3 -B -u scripts/model-lab/qualify_mobile_source_baseline.py --base "$HOME/llm-benchmark.r4fQz399"`, under the same bounded oneshot service settings used for CODER-112. Retain the once marker after any outcome. Read the generated receipt and raw reports before selecting any further trial.
