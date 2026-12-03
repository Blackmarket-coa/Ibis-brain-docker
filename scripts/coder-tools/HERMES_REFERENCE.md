# Existing Hermes reference — CODER-52

CODER-51 proved the requested Qwen sampler was applied, but its best candidate passed only 4/10 groups. Core tuple identity, stock conservation, duplicate reservation and conflicting pending request behavior remained broken. This follow-up evaluates the other model already on the owner's server. It does not claim Hermes is better before measuring it, reclassify Qwen's failed attempts or install another coding framework.

The existing `models/hermes-4_3_36b.gguf` must be a regular 72,311,393,216-byte file with publisher SHA-256 `1736823cf6effea7946a50bf4b39c6fc4878fd2aa2ed460588ca86f70f7e6076`. Missing or changed weights stop the test; there is no download. The qualified Aider image and owner-attested CODER-50 component receipt are reused with their exact identity checks. Three actual offline adapter fixtures run before inference. No image is built or pulled.

## Fixed scope and budgets

One Hermes author completion is allowed, with **no repair generation or new seed search**. It starts from the original three synthetic files and receives the unchanged public contract and Aider edit instructions. The original development and unrevealed sequence identities are reused; hidden tests, references and seeds remain outside all model messages and candidate mounts. The original/reference controls, host oracle and Node worker stay hash-frozen. The candidate must pass all ten development groups and the separate unrevealed sequence; failing either cannot trigger a repair.

Use the same pinned llama.cpp engine, embedded GGUF chat template with `--jinja`, alias `Hermes-Reference-Tools`, one slot, 8192-token context, 16 physical cores and a 96 GiB/no-swap limit. Check at least 128 GiB of available host RAM before starting this engine. The author profile translates the Hermes publisher's temperature 0.6/top-p 0.95/top-k 20 to this API, with seed 1, neutral repetition penalty 1.0 and neutral extra filters. Effective slot parameters, sampler chain and output budget must match after completion. This is a model-and-configuration reference, not a weights-only causal comparison with Qwen.

The author output limit remains 3072 tokens, including any reasoning counted by the engine. The transport allows at most 120 minutes and the outer author/test/review session at most 150 minutes; the model cannot request an extension. These explicit isolated-reference limits do not change the default 45-minute sessions or 10-minute Qwen transport. Source/permission/disk guards continue throughout the longer wait, including the post-generation secret scanner. Both coding pauses, the shared generation lock and 40 GiB root reserve remain required.

Hermes was previously measured near 0.64 generation tokens/s on this server. That is historical evidence, not a promised rate for this context. A near-limit completion alone could take about 80 minutes at that rate. An incomplete/no-edit/out-of-scope result fails rather than obtaining another attempt.

After author verification, stop and verify **only this attempt's owned Hermes engine and HTTP helper** before starting an owned Qwen engine for the fresh schema-constrained review. Confirm container identity/owner labels and stopped state before proceeding. The reviewer receives only the public contract and final candidate, without author history, scores, feedback, seeds or reference source. This separates author and review weights; the deterministic host tests remain the acceptance oracle. Reviewer approval cannot override any failed group. The existing owner GUI/model service is not stopped, restarted or reused by this experiment.

This is a disclosed development task and a one-candidate model reference. A pass still requires unseen repository tasks, repeated runs, broader recovery/security qualification and explicit release of the coding pauses. A failure does not prove every Hermes workflow is incapable, and does not start automatic retries or select another model without a declared comparison.

## Evidence and execution

New evidence is under `coder-tools/hermes-reference.*`; the outer and nested manifests bind the sampler, author/reviewer identities, test results, patch, component reuse and cleanup. `reference-model.json` records the verified file digest, resource allocation and timing bounds. Raw/verified effective sampler files are retained. Existing failed attempts are read as evidence only and remain unchanged. Production/app repositories, task records, services, databases and dependencies are outside this test.

```bash
python3 -B -m unittest discover -s scripts/coder-tools -p 'test_*.py' -v
python3 -B -u scripts/coder-tools/qualify_hermes_reference.py \
  --base "$HOME/llm-benchmark.r4fQz399" \
  --tool-receipt "$HOME/llm-benchmark.r4fQz399/coder-tools/aider-adapter.6b8dgez6/tool-receipt.json" \
  --prior-receipt "$HOME/llm-benchmark.r4fQz399/coder-tools/adversarial-model-tools.twxbspgf/manifest.json"
```

Run through the pinned persistent systemd launcher with a 3-hour outer timeout. Laptop disconnection does not terminate the job; stopping journal-following does not stop inference. The printed emergency stop targets only the attempt-owned model container. A missing local image, resource shortage, digest mismatch, timeout or failed behavioral check stops acceptance with evidence. No broad editing worker is enabled.

Local validation: all 107 checks passed in the isolated pinned Aider environment, including actual offline edits using both model aliases and declared sampler profiles. Tests cover fixed time limits with continued source/disk/pause checks, artifact size/digest/type and memory rejection, refusal to start review after unowned/mislabelled/stuck author containers, and orchestration requiring exactly one author call, unrevealed verification on success and stopped-author-before-review ordering. Plain host Python skips five package-specific tests because Aider is isolated; real-image fixtures remain mandatory. Actual Hermes loading, timing, effective sampler and coding outcome are pending Fedora.

Primary artifact and profile references:

- [Publisher's exact GGUF and SHA-256](https://huggingface.co/NousResearch/Hermes-4.3-36B-GGUF/blob/9ce6f623874b8e9cb7617c399b67cec820b7a594/hermes-4_3_36b.gguf)
- [Publisher template and sampling notes](https://huggingface.co/NousResearch/Hermes-4.3-36B-GGUF/blob/9ce6f623874b8e9cb7617c399b67cec820b7a594/README.md)
- [Pinned llama.cpp API](https://github.com/ggml-org/llama.cpp/blob/918fe468d/tools/server/README.md)
