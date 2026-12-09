# CODER-70: one distinct structured/publisher configuration trial

## What CODER-69 established

The owner supplied the complete saved response and application audit. The atomic-claim,
distinct-tuple and frozen-receipt requirements were present in the request. Temperature
was 0, seed 1, max_tokens 3072. Output stopped normally at 1169 completion / 2602 prompt
tokens (3771 total, zero cached prompt tokens). It was not truncated. Aider completed with
no denied edits, malformed responses or reflection pending. Declared, reported and changed
files were exactly inventory.mjs and reservations.mjs. The model explicitly said keys.mjs
was already correct and intentionally left its colon-concatenation key unchanged. It also
incorrectly described deducting stock only after the awaited hook as a fix.

This is a model reasoning/coverage failure under the greedy Aider configuration, not evidence
of lost edits. Preserve the 6/10 result, original raw response, root SHA-256
`f8d6c5d419c8a49cbddc904a2a29a076a40676225226891e7713dfcf0ad49d96` and `coder-69-once`.
The new trial verifies that exact receipt and hashes of the old request/response/key/patch,
but does not send them, their findings, test results or a reference solution to the model.

## Hypothesis and exact changes

The [official Next card](https://huggingface.co/Qwen/Qwen3-Coder-Next#best-practices), checked
December 9, 2026, recommends temperature=1.0, top_p=0.95, top_k=40. Apply those values to
the existing Q4_K_M artifact as an experiment, not a guarantee that unquantized benchmark
quality transfers. Seed=1 and explicit neutral extra filters are local experiment choices:
repetition penalty 1, window 8192, min_p 0, typical_p 1, and disabled DRY/XTC/presence/frequency/
mirostat/dynamic-temperature/top-n-sigma filters. Inspect the completed slot to reject ignored
or changed effective settings and output budget.

This trial also changes the author interface: one direct local schema-constrained JSON
response containing complete text for all three files. It does not invoke Aider, modify its
qualified code/image, or claim a new Aider profile has been qualified. The schema and host
source validator are reused from the historical structured-author contract. Required fields
prevent omitted file fields; they cannot force correct algorithms or meaningful edits.
The exact serialized packet must come from the source/secret-gated copy before transport.

The public contract and original buggy source remain the only task content. No repair hints,
old response, collision witness, host verifier, trusted reference or generated test inputs
enter the model messages. No extra model plan or reviewer is generated. This is still a
known disclosed development task, with historical sequence reuse. Because sampler, prompt
scaffold and output method change together, a result belongs to the **joint configuration**;
do not attribute an improvement exclusively to temperature or compare it as pure model quality.

## Fixed execution and acceptance

- One new budget, at most one 3072-token completion, no feedback repair, seed sweep or
  automatic fallback. Durable `coder-tools/coder-70-once` blocks repeat invocation; the
  failed CODER-69 marker is retained and never reset.
- Reuse unchanged CODER-69 workflow controls: original baseline fails expected groups,
  reference passes both sequences and expanded identity, percent-alias mutation fails the
  expanded audit. Generation is blocked if any control is inconsistent.
- Reuse the same model revision, exact four shards, immutable engine and Node client,
  8192 context, 16-core cpuset, 96 GiB/no swap, one slot and small batch. Rehash existing
  shards before use; require 128 GiB available RAM before loading. No model/image download,
  conversion, package installation, paid API or new hardware.
- Keep both pauses, existing worker lock, 40 GiB reserve plus 6 GiB headroom. Read-only
  model-only mount, non-root and existing inspected isolation profile, no external network
  or published ports. Candidate code executes only in the existing disposable Docker
  runtime; the independent oracle remains on the host, not in model/candidate mounts.
- Validate complete normal-stop JSON/source scope and actual token count; no fence stripping,
  guessed files or partial application. Save sources and a diff in the new evidence directory.
  All ten development groups must pass before the second bound sequence, then expanded
  identity. No later verification or generation follows a failed prerequisite.
- Verify owned container cleanup and final receipt/source/disk/pause guards. Preserve every
  failure. A passing patch stays awaiting_review; model_qualified, worker_connected,
  automatic_coding_enabled and production_services_changed remain false. No deployed code,
  assistant service or model weights are changed by this trial.

## Validation and running

The combined local lab suite has 48 tests (10 new). It covers exact failed-trial binding,
the publisher three values versus explicitly chosen filters, mandatory file/schema scope,
absence of old feedback/reference in the prompt, one bounded transport, truncated/over-budget
rejection, unreleased packet rejection, effective-sampler rejection, separate durable budget
and cleanup failure. Earlier independent controls remain intact. No model ran in local
unit tests, and Fedora CODER-70 outcome remains pending.

```bash
python3 -B -m unittest discover -s scripts/model-lab -p 'test_*.py' -q
python3 -B -u scripts/model-lab/evaluate_structured_next.py --base "$HOME/llm-benchmark.r4fQz399"
```

Use the bounded user systemd launcher. No hosted CI is requested; files remain outside the
existing workflow path filters. Even if this known task passes, unseen repository tasks,
repeated runs, maintainer review and independent reviewer accuracy remain separate gates.
