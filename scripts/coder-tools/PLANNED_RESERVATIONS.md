# Planned, schema-constrained repair — CODER-49

The CODER-48 blind author attempt failed strict JSON because Qwen returned a Markdown fence. The separate saved-answer replay then established real behavioral failure: only 2/10 groups passed. Evidence is `coder-tools/reservation-diagnostic.u7b_s1pg/manifest.json`. Keys collided, concurrent inventory allocation failed, and six groups stopped at the unfrozen-receipt check. Their later assertions were not reached. The invalid-quantity and rollback-interleaving groups passed. A successful diagnostic service is not a successful coding benchmark.

CODER-49 changes the workflow, not the behavioral contract or model weights. It tests a source-grounded plan, server-enforced JSON schemas and one bounded feedback repair. It retains the failed blind baseline and measures assisted repair separately. It does not install another overlapping agent framework or enable either paused worker.

## Workflow and acceptance

1. Verify the successful CODER-47 receipt and retained artifact hashes. Require both pause files, the 40 GiB root reserve and the existing coding-model lock. Reuse the unchanged CODER-48 original, reference, protocol adapter, verifier, secret scanner and container controller.
2. Draw different development and unrevealed sequence seeds. The original must reproduce four named defects. The reference must pass all ten groups on both sequences before inference begins. Neither reference, seed, verifier nor control result enters model messages.
3. Ask Qwen for a plan covering identity, inventory and idempotency. Each step must cite an exact substring from the original file and propose a change against the public contract. Grounding and shape are checked; a valid plan is not proof that its reasoning is correct.
4. Request a complete three-file candidate using the public contract, approved source binding and plan. The model may revise its own plan. Every response is constrained by a JSON schema at the engine and checked independently by the existing strict host parser. There is no Markdown stripping, JSON repair, parser fallback or relaxation of file/API/size restrictions.
5. Gitleaks scans the new snapshot before the fixed offline Node container executes it. The host runs all ten development groups. If they pass, continue without another author generation. Otherwise, permit exactly one repair request, exposing only bounded group names and first failed public-contract assertions. The model receives its current files, not the reference, test bodies, expected random operations, raw runtime logs or seeds. It must recheck the full contract because a group stops at its first failed assertion. Runtime/protocol failures and unchanged output stop the attempt rather than triggering ordinary retries.
6. Once a candidate passes development, verify it against the unrevealed sequence. A failure here cannot trigger another repair or be fed back into author messages. This is another random sequence of the same ten behavioral groups, not a new held-out repository task or untouched benchmark distribution.
7. Review the final valid candidate with fresh messages containing only the public contract and candidate. The reviewer sees no plan, feedback or verification results. It must cite each candidate area and report `approve` or `needs_changes`; exact quotations and structure are checked. Development, unrevealed checks, grounded approval, guards and cleanup must all pass for acceptance. Review cannot override failed tests. A final candidate that exhausts development still receives a blind review for diagnosis, but cannot qualify.

There are at most four model requests: one plan, up to two candidate generations and one review. Candidate output is capped at 3,072 tokens; plan/review at 768/1,024. The same pinned Qwen weights, 8,192-token context, single slot, 16 physical cores and 48 GiB/no-swap inference profile are retained. All requests set `cache_prompt=false`. The schema wrapper is explicitly included in saved request JSON. A schema compilation, HTTP, truncation, scope or validation failure stops the run; no unconstrained fallback is attempted.

The private HTTP client, 2 CPU/512 MiB candidate runtime, read-only mounts, no network/published ports, non-root user and source/harness hash checks are inherited from CODER-48. No model receives real repositories, credentials or member content. Node VM/import restrictions remain defense in depth; Docker is the execution boundary, and deliberate malicious protocol forgery is not qualified by this test. Both coding workers remain paused, and no application repository, owner task or production service changes.

## Evidence and limits

The distinct stage is `schema-planned-reservation-repair`, under `coder-tools/planned-reservations.*`. Each model request/response, candidate snapshot/scan, host report, seed, source hash, plan, attempt count, grounded review, resource inspection and cleanup result is retained. `worker_connected=false` and `automatic_coding_enabled=false` remain explicit. A failure records its active stage and exits nonzero. Prior evidence and CODER-48 results are not overwritten.

Fresh messages use the same model weights, so this is not independent model judgment. Tests provide the independent behavioral gate. One assisted success would not establish difficult new-task performance, repeated-run reliability, broad repository coverage, worker integration or production readiness. If this fixed-budget workflow remains inadequate, compare another model or editing adapter on recorded tasks instead of weakening the contract or continuing corrective retries without a bound.

Eighty-four local checks passed. Seven added checks cover schema declarations and strict/grounded plans; two-candidate exhaustion despite model approval; unrevealed failure without another repair; reviewer blindness and seed isolation; fatal runtime/unchanged-output handling; review/host-report rejection; and actual Node execution of a known failed candidate followed by the trusted reference repair on both sequences. The positive repair in that local control is a fixture, not Qwen output. Actual engine schema enforcement, model planning/repair quality and model review require Fedora.

Run from the pinned Ibis checkout:

```bash
python3 -B -m unittest discover -s scripts/coder-tools -p 'test_*.py' -v
python3 -u scripts/coder-tools/qualify_iterative_reservations.py \
  --base "$HOME/llm-benchmark.r4fQz399" \
  --prior-receipt "$HOME/llm-benchmark.r4fQz399/coder-tools/adversarial-model-tools.twxbspgf/manifest.json"
```

Pinned engine protocol reference: https://github.com/ggml-org/llama.cpp/blob/918fe468d/tools/server/README.md#post-v1chatcompletions-openai-compatible-chat-completions-api

The pinned README documents `response_format.type=json_schema` and the `json_schema:{name,strict,schema}` wrapper. Host validation remains required regardless of engine grammar enforcement.

**Fedora result:** commit `63329576ca40aa1e83cad0050cddfb8041087854` passed 84 harness checks and all required original/reference controls. In `coder-tools/planned-reservations.3l4uqck3/manifest.json`, planning and schema output completed, but candidate 1 passed only 2/10 development groups. Keys collided, concurrent stock allocation failed and six groups stopped at changed receipt fields. Candidate 2 returned exactly the same source (`finish_reason=stop`, 1,075 completion tokens, 3,092 prompt tokens, no API error). The fixed no-change guard stopped it before candidate-2 testing, unrevealed candidate verification or fresh review. Owned containers were cleaned up. CODER-49 remains failed and coding remains paused. The next [Aider editing-adapter comparison](AIDER_COMPARISON.md) is separate and retains these failures.
