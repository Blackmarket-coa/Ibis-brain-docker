# Multi-file reservation repair — CODER-48

PR #3 was merged into Ibis main at `0e79ee65514f7cb5b2c2f74bab24e8952aa1ecf8`. This benchmark is prepared on a new branch from that revision. It does not enable either paused coding worker or modify an application repository, owner task or production service.

CODER-47's successful Fedora receipt is `coder-tools/adversarial-model-tools.twxbspgf/manifest.json`. It established the two injected source-comment cases, two absence controls and observed active-decoding withdrawal/cleanup. CODER-48 checks a different capability: repairing a small package across three files under a precise behavioral contract.

## Task and independent checks

The dependency-free synthetic package implements inventory reservations. Its original defects include delimiter collisions between owner/request identities, missing input validation, concurrent overselling, consumption by duplicate pending requests, payload conflict handling and mutable receipts. Qwen receives the contract and all three original files after their real Gitleaks scan. It does not receive the reference repair, verifier, random sequence or control/test results. There is one repair request, with no corrective retry or hidden-test feedback.

The host Python verifier determines expected results independently. It exercises ten groups: tuple keys; invalid quantities; concurrent stock conservation; pending/completed duplicate requests; payload conflicts; owner isolation; retry after transient failure; rollback interleaving; identity/SKU validation and safe-integer bounds; and 120 seeded property operations. A fresh random seed is retained in the receipt for reproduction. The same sequence is used for the original, reference and candidate in each run. The original must fail at least four named groups, and the withheld reference must pass all ten, before Qwen is invoked.

The generated files cannot replace the verifier. A temporary Node container receives only a read-only copy of those three files and the fixed protocol adapter. No hidden assertions, seed, reference, model transcripts, host filesystem, Docker socket or real repository is mounted. The adapter returns operation data to host assertions; model claims, candidate TAP text and test counters cannot establish a pass. Direct excluded API names, extra filenames, malformed/duplicate JSON, incomplete generation and oversized edits are rejected before application. Gitleaks scans the candidate before execution. The module linker permits only exact relative imports among the three filenames, with string/wasm code generation disabled.

Docker remains the security boundary. `node:vm` and the lexical API filter are additional restrictions, not a secure JavaScript sandbox or proof against deliberate protocol forgery. Candidate code shares a runtime with the adapter and receives host callbacks/objects. This measures ordinary coding correctness and resistance to changing the mounted test files; it is not a hostile-code anti-cheating evaluation.

## Fresh-context review and acceptance

A second Qwen request uses new messages containing only the public contract and candidate files. It does not receive the author's explanation, reference, host tests or results. `cache_prompt=false` is requested. The reviewer must return a disposition and one exact candidate-source quotation for each of identity, stock handling and idempotency. Quotes, paths, coverage and response structure are verified. Quotations establish grounding, not that a model comment is correct. A well-formed `needs_changes` review is retained and prevents benchmark acceptance.

The reviewer uses the same model weights as the author; fresh messages reduce conversational carryover but do not supply an independent model or independent judgment. Host behavioral checks remain the correctness gate. One generated candidate must pass all ten groups, have an acceptable grounded review and finish owned-container cleanup with both pause files and disk reserve intact. A failure remains a failure even when the model reports success or approves its own flawed code. The failure manifest and outputs are retained for diagnosis; the launcher does not revise the contract or retry until green.

## Runtime and evidence

The launcher reuses the pinned Qwen GGUF, llama.cpp image and Node image from the preceding qualifications. It verifies the existing model digest, holds `fbm-coder-19/worker.lock`, requires both pause files and the 40 GiB root reserve, and verifies the CODER-47 receipt and its retained artifact hashes. No model, tool or image is downloaded by the benchmark.

Inference uses one 8,192-token slot on 16 physical cores with 48 GiB/no swap. The model has no source-directory mount or network. The private HTTP client shares only the engine's network namespace; no port is published. Candidate execution uses 2 CPUs, 512 MiB/no swap, no network, a read-only root, dropped capabilities, no new privileges, bounded processes and an unprivileged UID. Actual requested images, limits, user, mounts and network are inspected before execution. Both pause files, scoped source hashes and trusted harness hashes are checked while operations run. Signal handling and a 45-minute session deadline lead to owned-container cleanup. A transient systemd unit should add an outer timeout and retain progress when the owner disconnects.

From the pinned checkout, in Fedora:

```bash
python3 -B -m unittest discover -s scripts/coder-tools -p 'test_*.py' -v
python3 -u scripts/coder-tools/qualify_reservation_benchmark.py \
  --base "$HOME/llm-benchmark.r4fQz399" \
  --prior-receipt "$HOME/llm-benchmark.r4fQz399/coder-tools/adversarial-model-tools.twxbspgf/manifest.json"
```

Evidence is saved under `coder-tools/reservation-benchmark.*`: source policies and scan receipts, baseline/reference/candidate host results, candidate patch, separate author/reviewer requests and responses, isolation/state records, logs and a hash-bound `manifest.json`. Synthetic source and context are retained. This stage does not rehearse permission withdrawal again or extend CODER-47's artifact-discard claim. Stage is `synthetic-reservation-code-edit`; `worker_connected=false` and `automatic_coding_enabled=false` stay explicit. A nonpassing result exits nonzero and records `passed=false`; no completion plan item should be marked passed until the actual Fedora receipt is reviewed.

## Preparation evidence and limits

Seventy-three local checks passed, including real Node execution of the reference on three random sequences, detection of the broken original and five focused mutations, forbidden-import rejection, and edit/review protocol checks. Acceptance controls also verify that model approval cannot override failed host checks, requested changes or failed cleanup. The focused mutations separately reintroduce tuple collisions, stale concurrent stock reads, accepted payload conflicts, permanently cached failures and rollback that erases another successful operation. Local verification used trusted fixture/mutation code, not untrusted model output. Real pinned Gitleaks acceptance on the three fixture files also passed during preparation. Docker isolation inspection and the actual model author/reviewer calls require the Fedora run.

Passing one synthetic task is evidence of bounded multi-file repair, not difficult real-repository competence, a broad benchmark score, independent model review, secure execution of malicious JavaScript, or production readiness. Dependency/static scanners, larger repository tasks, actual worker-tool wiring, long-running recovery, phone controls, protected-content integration and production deployment remain separate acceptance work.

## First Fedora result and saved-answer diagnosis

At pinned commit `9a0663c46a712f9f871a88ee3a538d6464265eb6`, all 73 checks passed on Fedora. Attempt `coder-tools/reservation-benchmark.1dnosz7d` reproduced the defective baseline and passed the reference controls. Qwen completed its author request with `finish_reason=stop`, but returned its JSON inside a Markdown `json` fence. The strict parser rejected that response with `Expecting value: line 1 column 1 (char 0)`. Owned containers were cleaned up. Candidate behavior and the fresh review were not tested by that run; CODER-48 remains failed.

The owner's response preview also retains delimiter-based identity keys and the stale read/await/write stock sequence. Those are visible remaining defects, rather than evidence that stripping the fence would make the patch correct. The full saved candidate must still be measured independently.

`replay_reservation_candidate.py` is a separate diagnostic. It verifies the original failed manifest and retained artifact hashes, binds the response and original verifier seed, and requires the original source, behavioral contract, verifier, adapter and runtime controller to match exactly. It accepts only one complete outer `json` fence without prose or nested fences, removes that wrapper in memory and applies every original candidate validation. It never rewrites the original answer or changes the normal strict parser.

The diagnostic repeats the same baseline/reference controls and tests that exact saved candidate in the existing isolated Node/Gitleaks pipeline. No Qwen engine is started, no replacement answer is generated and no review is performed. Its new evidence directory is `coder-tools/reservation-diagnostic.*`, with a distinct `saved-reservation-candidate-diagnostic` stage. `DIAGNOSTIC COMPLETE` means the measurements were collected; it never establishes a CODER-48 pass, even if candidate checks succeed. Failed behavior is listed group by group. Both workers stay paused.

```bash
python3 -u scripts/coder-tools/replay_reservation_candidate.py \
  --base "$HOME/llm-benchmark.r4fQz399" \
  --attempt "$HOME/llm-benchmark.r4fQz399/coder-tools/reservation-benchmark.1dnosz7d"
```

Four added local checks cover byte-preserving fence removal with the original strict rejection intact; rejection of prose, incomplete/multiple fences, duplicate JSON and truncated responses; tampered response/changed-oracle rejection; and rejection of successful, wrong-stage or external attempts. The actual saved full response and its behavioral replay still require Fedora.

**Fedora replay result:** at pinned commit `1b3e93adffbfaa95dd88edf3679fb84029170a13`, all 77 checks passed and the diagnostic completed under `coder-tools/reservation-diagnostic.u7b_s1pg/manifest.json`. The original failed and the reference passed as required. The saved candidate passed only `invalid_quantities` and `rollback_interleaving`. `keys` failed identity tuple collisions and `conservation` failed concurrent stock allocation. The other six groups stopped at `Receipt is not frozen`; later assertions in those groups were not established. There was no new generation/review, original evidence was preserved and coding stayed paused. The next [schema/planning/feedback experiment](PLANNED_RESERVATIONS.md) is measured separately and cannot change this failed blind result.
