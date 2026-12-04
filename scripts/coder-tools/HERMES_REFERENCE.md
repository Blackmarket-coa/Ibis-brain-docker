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

Local validation: all 107 checks passed in the isolated pinned Aider environment, including actual offline edits using both model aliases and declared sampler profiles. Tests cover fixed time limits with continued source/disk/pause checks, artifact size/digest/type and memory rejection, refusal to start review after unowned/mislabelled/stuck author containers, and orchestration requiring exactly one author call, unrevealed verification on success and stopped-author-before-review ordering. Plain host Python skips five package-specific tests because Aider is isolated; real-image fixtures remain mandatory. The original runtime result is recorded below; loading and sampler verification completed, while the coding attempt failed. Exact timing was not included in the supplied result.

Primary artifact and profile references:

- [Publisher's exact GGUF and SHA-256](https://huggingface.co/NousResearch/Hermes-4.3-36B-GGUF/blob/9ce6f623874b8e9cb7617c399b67cec820b7a594/hermes-4_3_36b.gguf)
- [Publisher template and sampling notes](https://huggingface.co/NousResearch/Hermes-4.3-36B-GGUF/blob/9ce6f623874b8e9cb7617c399b67cec820b7a594/README.md)
- [Pinned llama.cpp API](https://github.com/ggml-org/llama.cpp/blob/918fe468d/tools/server/README.md)

## Completed Fedora result — CODER-52

The owner supplied the completed result from `coder-tools/hermes-reference.1_79_5xa`, comparison `comparison.s7bsbsyd`, run at commit `557765bc0ac4a5d662322f51f708bb8ac6878231`. The Hermes response was complete (`finish_reason=stop`), with 1345 completion tokens, 2858 prompt tokens and no cached prompt tokens. Effective temperature ~0.6, top-p ~0.95, top-k 20, repetition penalty 1.0, the neutral filters and 3072-token output budget were verified.

The single candidate passed 5/10 groups: invalid quantities, duplicate concurrency, transient retry, rollback interleaving and validation/bounds. Tuple keys collided, concurrent stock conservation failed, pending conflicting payloads were accepted, owner isolation rejected a reservation and sequential receipt data differed. The development failure prevented the unrevealed candidate sequence. The temporary Hermes author was verified stopped before Qwen review; review returned `needs_changes`. The one-candidate budget ended the run and owned-container cleanup passed. The result is a failed known-task attempt, not broad coding qualification. Both coding pauses remain required.

Do not infer that every requested edit block was applied from the old adapter's `completed=true` flag. A subsequent offline audit of the actual Aider 0.86 package reproduced a separate reporting bug: a response with one valid and one unmatched scoped block changed one file, recorded one malformed response/reflected error inside Aider, yet the wrapper marked completion true. Existing host checks prevented a false coding pass. The new guard rejects a pending reflection/application error or a no-edit response and records declared paths, reported edit paths and actual changed files. It preserves the partial workspace as failed evidence and makes no extra completion. Two actual-package regression cases cover partial rejection and a fully applied multi-file response. This does not establish that CODER-52 encountered that bug; its saved request, proposed response, patch and logs still require inspection, with no new inference.

## Saved-artifact audit completed

The owner supplied the saved request coverage, raw proposed blocks, applied patch and application messages. All four checked contract clauses were present, all three proposed replacements appear in the applied patch, and Aider logged each file applied. This audit rules out the separately reproduced partial-application reporting bug as the explanation for CODER-52. The generated code itself kept the colliding `owner + ":" + requestId` key, delayed the stock claim until after `await`, and omitted pending-payload conflict checks. Preserve the failed model/workflow result. [CODER-53](AIDER_APPLICATION_QUALIFICATION.md) now prepares offline qualification of the corrected adapter without another inference run.
