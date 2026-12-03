# Pinned Aider editing adapter and local-model comparison — CODER-50

CODER-49's schema-enforced plan and first candidate completed, but the candidate passed only 2/10 groups. After receiving the first-failure feedback, Qwen returned exactly the same source. The host stopped at its no-change guard before a second test, unrevealed candidate sequence or review. The response was complete (`finish_reason=stop`), with 1,075 completion tokens and no API error. Evidence: `coder-tools/planned-reservations.3l4uqck3/manifest.json`. This failed result is retained alongside the failed CODER-48 blind baseline.

CODER-50 compares an established edit adapter while retaining the same model, behavioral contract, verifier, control fixtures and bounded candidate budget. It does not promote either earlier failure, modify application repositories or enable the paused workers. Aider is an optional capability experiment, not a requirement to install every overlapping agent framework.

## Package and runtime qualification

Aider 0.86.0 is pinned to upstream tag commit `a4be6ccd87ebaa59b361f3f028d116ce1761b626`. Its wheel SHA-256 is `386be777c7197494a020337f18c15660fe32a5b4a350123e583bd07ad25365d8`, verified against the publisher's PyPI metadata. `aider-packages.json`, `requirements-aider.txt` and `requirements-aider-build.txt` bind all 120 selected distributions and their artifact hashes, including pip 25.2 and the setuptools/wheel bootstrap. The sole source artifact is pyperclip 1.9.0; it builds using the pinned bootstrap with build isolation disabled. Browser/help extras and model weights are not installed by this step. Installed distribution licenses remain in their package metadata. Version/hash pinning records identity; dependency-vulnerability acceptance remains separate.

The separate image uses official Python 3.12.16 at immutable index `sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64`. The release requires Python >=3.10,<3.13, so it does not reuse Serena's Python 3.13 environment. Before installation, the build asserts Python 3.12. It installs hash-checked requirements, runs `pip check`, verifies the exact installed distribution inventory, and records Python/OS package metadata. Tiktoken's two public encodings are prefetched using its packaged expected-hash checks. The final image ID binds the resulting layers. Build-time downloads occur without any owner/member source mounted. Build flags request 2 CPU/4 GiB/no swap; runtime isolation is inspected separately. No host pip/npm, existing AI-service image or application dependency is changed.

The first acceptance uses the actual Aider Python edit API and synthetic model completions in three offline containers: apply a known SEARCH/REPLACE edit; reject an unknown declared filename; reject a shell block without execution. This is adapter/boundary evidence, not actual model performance. Each container uses no network, a read-only root, unprivileged 1001:1001, 2 CPUs, 2 GiB/no swap, bounded processes, dropped capabilities and no new privileges. The source directory is read-only with only the three individual synthetic files overmounted writable. New state/log files have a separate owned mount; the adapter itself is read-only. Source symlinks and external mounts are rejected before Docker creation. Actual images, binds, user, capabilities, network and limits are inspected.

The raw declared edit paths are checked before Aider's filename correction: an offline test demonstrated that an unknown filename can otherwise be retargeted to an existing file by matching its contents. Both the declared paths and actual edit destinations must belong to the three-file allowlist. Shell blocks are rejected. Shell suggestions/execution, Git lookup/commits, automatic lint/tests, URL/file-mention ingestion, clipboard context, telemetry, cache pings and autonomous reflections are disabled. The programmatic API avoids CLI dotenv/config/update behavior. It does not mount a real repository, credentials, member content, Docker socket or hidden verifier.

## Actual Qwen comparison

With `--evaluate-model`, the same job proceeds only after all offline fixtures pass. It reruns the original failure controls and the reference on development and separate unrevealed sequences. It verifies and starts the existing Qwen GGUF using the established 16-core, 48 GiB/no-swap, single-slot, 8,192-token profile. There is no model download. Both pause files, the worker lock, source/harness checks and 40 GiB root reserve remain required.

Aider receives exactly the three synthetic files and the public behavioral contract. Each candidate uses a fresh short Aider editing session, its standard diff prompts/parser/application, no repository map and at most one completion. This is a scoped editing-API experiment, not the full interactive/autonomous CLI. A trusted `Model.send_completion` transport adapter calls only `http://127.0.0.1:8080/v1/chat/completions` in the owned inference namespace, with fixed alias, seed 1, temperature 0, 3,072-token output and no retries. It bypasses provider routing and API credentials; all token/cost metadata is supplied locally. Requests/responses, hashes and actual usage are retained. Incomplete output, unexpected tools, out-of-scope edits and extra completion attempts fail. Runtime containers have no route to external services or production networks.

After each edit, ordinary host code validates all three source files, Gitleaks scans the snapshot, and the unchanged Node/Python verifier measures behavior outside Aider's control. Only bounded public-contract failures may be returned for one repair. At most two candidates are generated. Unchanged output stops the attempt. A development-passing candidate must pass another unrevealed random sequence; that failure cannot trigger another repair. The sequence is from the same behavioral task, not a new unseen repository task.

A separate schema-constrained Qwen request reviews the final valid candidate without the author history, plan, test results, feedback or seeds. Source quotations and review structure are verified. Approval cannot override test failure. The reviewer uses the same weights and is not an independent model. Original/reference sources, hidden test bodies and seeds never enter model messages. Neither Aider's exit code nor its own assertions establish coding success; host tests, unrevealed checks, grounded review and cleanup must agree.

## Fedora result — December 3, 2026

The owner supplied the completed CODER-50 receipts from `coder-tools/aider-adapter.6b8dgez6` and `comparison.d1no513f`. The component tool receipt passed all three real-image fixtures. Both actual Qwen/Aider candidates passed only 2/10 behavioral groups (invalid quantities and conservation), so the combined experiment failed. Keys collided and rollback interleaving lost stock or undid another success. Six other groups stopped at receipt-data mismatches in candidate 1 and at unfrozen receipts in candidate 2; behavior beyond those first assertions is not established. The fresh-context same-model review returned `needs_changes`.

Both editing calls completed with no denied edits and `finish_reason=stop`; candidate usage was 1,171/1,744 completion tokens. The comparison exhausted the declared two-candidate budget. Outer and comparison manifests recorded `passed=false`, `models_evaluated=true` and `owned_containers_cleaned=true`. Both coding pause files remained set. This is a qualified editing component and an unsuccessful coding comparison, not broad worker qualification. The journal recorded service exit 1/FAILURE; the separate inactive-service snapshot reporting success does not override those receipts.

Next, combine the existing-model/image inventory and runtime sampler audit before declaring the next comparison. Reuse the installed Aider image only after checking its receipt, image ID and runtime identity. These runs explicitly used temperature 0. The [publisher generation configuration](https://huggingface.co/Qwen/Qwen3-Coder-30B-A3B-Instruct/blob/c0ca79e77eaff38abb4b0709051148f5280fb4aa/generation_config.json) instead specifies sampling with temperature 0.7, top-p 0.8, top-k 20 and repetition penalty 1.05. That difference is untested here and does not establish the cause of the failures. A later sampler experiment must be recorded separately with unchanged behavioral checks, a fixed declared budget and no selection of only successful seeds. The existing Hermes FP16 model is another possible reference after verifying identity and a suitable resource/time profile; neither alternative has passed this benchmark. No model download or new adapter installation is implied. This task has already been disclosed during development, so a later pass still requires unseen tasks and repeated-run acceptance.

## Evidence, execution and preparation

The outer directory is `coder-tools/aider-adapter.*`. `tool-receipt.json` has stage `aider-offline-edit-fixtures`, with `models_evaluated=false`; it can establish that component even if the subsequent model comparison fails. The nested `comparison.*/manifest.json` records stage `aider-qwen-reservation-comparison`, actual model results, attempts, unchanged-source/budget failures, review, patch and cleanup. The outer manifest reports tool and model results separately. Both `worker_connected=false` and `automatic_coding_enabled=false` remain explicit. Image/package presence and one synthetic success do not qualify broad coding or production use. If the bounded Aider comparison also fails, use the retained evidence to compare another model rather than weaken tests or add unlimited retries.

Ninety-one local checks passed in the isolated Aider environment. This includes three actual-package offline fixtures with socket connections denied and zero observed network attempts; package lock consistency; symlink/out-of-scope mount rejection before container creation; and the existing behavioral, source-gate and bounded-workflow checks. Complete offline hash-locked dependency resolution was also checked against the downloaded artifacts. Local checks do not execute Docker or Qwen. On Fedora's host, the three package-specific unit tests may be skipped because Aider is deliberately installed only in the separate image; the actual three fixtures are then mandatory inside that image.

```bash
python3 -B -m unittest discover -s scripts/coder-tools -p 'test_*.py' -v
python3 -u scripts/coder-tools/qualify_aider.py \
  --base "$HOME/llm-benchmark.r4fQz399" \
  --prior-receipt "$HOME/llm-benchmark.r4fQz399/coder-tools/adversarial-model-tools.twxbspgf/manifest.json" \
  --evaluate-model
```

Run it in the provided persistent systemd job so laptop disconnection does not interrupt it. The launcher builds and verifies a new AI-tool image; it does not consolidate or deploy a permanent Ibis application installation. Existing release-layout/resource inventories and broader security/recovery acceptance remain open. A build failure can leave downloaded layers; no unrelated Docker cleanup is performed.

Primary identities and API implementation:

- https://github.com/Aider-AI/aider/releases/tag/v0.86.0
- https://pypi.org/pypi/aider-chat/0.86.0/json
- https://github.com/Aider-AI/aider/blob/a4be6ccd87ebaa59b361f3f028d116ce1761b626/pyproject.toml
- https://github.com/Aider-AI/aider/blob/a4be6ccd87ebaa59b361f3f028d116ce1761b626/aider/coders/base_coder.py
- https://github.com/Aider-AI/aider/blob/a4be6ccd87ebaa59b361f3f028d116ce1761b626/aider/coders/editblock_coder.py

CODER-51 prepares one fixed publisher-style sampler comparison using the qualified image and unchanged oracle; see [SAMPLING_COMPARISON.md](SAMPLING_COMPARISON.md). Its actual Fedora result remains pending.
