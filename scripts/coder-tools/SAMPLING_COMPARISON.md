# Fixed Qwen sampler comparison — CODER-51

CODER-50 qualified the Aider image but both actual Qwen candidates passed only 2/10 behavioral groups and its fresh-context review returned `needs_changes`. The owner then confirmed both coding pauses, 96.3 GiB free disk and 347.4 GiB available RAM. Both recorded Aider requests explicitly used temperature 0/seed 1, with top-p, top-k, min-p and repetition penalty omitted. `LoadState=not-found` established that the inactive transient-unit snapshot no longer represented CODER-50's failed run; its manifests and failure journal remain authoritative.

This follow-up is one predeclared development comparison, not a new model download, image build, hidden task or broad coding approval. The existing tool receipt SHA-256 is `7366c2103cf42001ec368591c4146772df13c42bee2072095e3e3649f6bb5dbb`; the qualified Aider image is `sha256:acbbed09f6f3273c9d9e264740e09b101125c4d70fa1ae01f6aebf9d64f2802e`. Its installed image ID, 1001:1001 identity and owner label are checked before use. The original failed comparison, cleanup, requests and sequence identities must agree with their recorded artifact hashes. No previous failure is overwritten.

## Controlled change and budget

Author requests use the fixed `qwen-publisher-v1` profile: temperature 0.7, top-p 0.8, top-k 20 and repetition penalty 1.05, based on the pinned publisher generation configuration. Seed remains 1. llama.cpp's repetition window is explicitly the configured 8192-token context; min-p, typical-p, XTC, DRY, dynamic temperature, top-n-sigma, Mirostat, presence and frequency penalties are neutralized. This is an explicit translation to this engine, not a claim of bitwise equivalence to Transformers sampling. The adapter still permits one complete local response per invocation, with the same 3072-token output limit. Its legacy profile remains temperature 0/seed 1 for existing callers and the fresh-context reviewer.

The original public contract, broken source, reference implementation, host behavioral oracle and Node worker are unchanged and hash-checked. Reuse the original development and separate unrevealed sequence identities; neither sequence, the reference source nor test bodies enter model messages or candidate mounts. Public contract and Aider edit prompts are unchanged. At most two author generations and one public-failure feedback repair are allowed, with no seed search or extra retry. Unchanged source stops immediately. The unrevealed sequence is run only after development passes; it cannot trigger another repair. The fresh-context same-model reviewer keeps the old temperature-0 profile and cannot overrule test failures. This known development task does not substitute for unseen tasks, multiple runs or another model's judgment.

The small adapter change is checked in three real-package offline fixtures using the already-built image, without rebuilding it. The comparison then reruns original/reference controls, verifies the existing Qwen digest and launches the same 16-core/48 GiB/no-swap/single-slot/8192-context engine. After each author completion, the owned engine's `/slots` parameters must match the requested sampler and output budget, allowing only floating-point roundoff, with the pinned default sampler chain. Raw slot evidence is saved even if parameter verification fails. Missing or ignored settings stop acceptance; merely placing them in a JSON request is insufficient.

Both pause flags, the shared generation lock and 40 GiB disk reserve remain required. Existing isolated network/mount/identity/resource checks apply to every new container. No ports, external provider, repository, task-ledger writer, production service or dependency is attached. Owned containers are cleaned up and manifests preserve failure. The launch invokes no model download, package installer, Docker pull or build. Missing image/runtime artifacts stop rather than being installed implicitly.

## Execution and evidence

```bash
python3 -B -m unittest discover -s scripts/coder-tools -p 'test_*.py' -v
python3 -u scripts/coder-tools/qualify_sampling_comparison.py \
  --base "$HOME/llm-benchmark.r4fQz399" \
  --tool-receipt "$HOME/llm-benchmark.r4fQz399/coder-tools/aider-adapter.6b8dgez6/tool-receipt.json" \
  --prior-receipt "$HOME/llm-benchmark.r4fQz399/coder-tools/adversarial-model-tools.twxbspgf/manifest.json"
```

Use the provided persistent systemd launcher, not a browser session, for inference. The new evidence root is `coder-tools/sampling-comparison.*`; its outer `manifest.json` records the component binding, frozen oracle, sampler, model result and cleanup. The nested `comparison.*/manifest.json` records each candidate's independent groups, effective-sampler evidence, unrevealed result if reached, review and patch. Inspect the saved manifests and journal rather than treating `Result=success` from an unloaded transient unit as an experiment result.

Validation before Fedora: all 99 host checks passed in the actual pinned Aider environment, including real offline legacy and publisher-profile edits with socket access denied. Default host Python passes 95 checks and skips four package-specific checks because the package is isolated. Sampler receipt checks reject missing/changed/busy/multiple-slot/budget/chain evidence; reuse checks reject changed receipts, requests, sequence/model identities and unverified cleanup. Actual Docker execution, effective engine parameters and coding outcome remain pending Fedora. Even a pass leaves broader coding paused; a failure stops this sampler experiment instead of expanding its budget.

Primary references:

- [Qwen generation configuration at c0ca79e](https://huggingface.co/Qwen/Qwen3-Coder-30B-A3B-Instruct/blob/c0ca79e77eaff38abb4b0709051148f5280fb4aa/generation_config.json)
- [Pinned llama.cpp server API](https://github.com/ggml-org/llama.cpp/blob/918fe468d/tools/server/README.md)
- [Actual pinned default sampler chain](https://github.com/ggml-org/llama.cpp/blob/918fe468d/common/common.h)
- [Effective task-parameter serialization](https://github.com/ggml-org/llama.cpp/blob/918fe468d/tools/server/server-task.cpp)
- [Current/previous task slot serialization](https://github.com/ggml-org/llama.cpp/blob/918fe468d/tools/server/server-context.cpp)

## Completed Fedora result — December 3, 2026

CODER-51 at commit `75105e6b8b0d66af509f8169014eb768210afd6b` completed in `coder-tools/sampling-comparison.apjvv1cg`, nested comparison `comparison.9jjrdcff`. All three reused-image offline adapter fixtures and both reference controls passed. Both actual author completions had verified effective sampler parameters, including temperature ~0.7, top-p ~0.8, top-k 20, repetition penalty ~1.05, context-wide repetition window and 3072 output budget. The settings were applied; this attempt still failed.

Candidate 1 passed 2/10 groups (invalid quantities and rollback interleaving). Keys collided, concurrent inventory allocation failed, and six groups stopped at unfrozen receipts. Candidate 2 passed 4/10 (invalid quantities, transient retry, rollback interleaving, validation/bounds). It still had tuple collisions, incorrect stock conservation, duplicate consumption, accepted pending conflicts, rejected owner-isolation reservations and differing sequential receipt data. The reviewer returned `needs_changes`. The declared two-candidate budget ended the run. Actual generation and owned-container cleanup were recorded; coding remained paused. No unrevealed candidate sequence passed or broad coding qualification was established. Preserve the separate CODER-48/49/50 failures.

The next bounded existing-model reference is documented in [HERMES_REFERENCE.md](HERMES_REFERENCE.md); it does not extend CODER-51's retry budget.
