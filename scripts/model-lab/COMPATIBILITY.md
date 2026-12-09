# CODER-68: existing-engine load and constrained chat smoke

This follows the owner's completed CODER-67 acquisition, not another download.
Receipt: `coder-tools/model-acquisition.roeidqig/manifest.json`, SHA-256
`1e744f5927175743825ed6fb1318b06bffa4e539aabe4459901623451e23cc00`.
It reports four verified shards, models evaluated/qualified false, no service change,
50.76 GiB free and both coding pauses set. Retain this dated observation separately from
new engine evidence. The owner supplied the receipt fields and service journal; this
repository preparation has not directly inspected the server filesystem.

The running assistant's existing immutable llama.cpp image is
`ghcr.io/ggml-org/llama.cpp@sha256:d69b6baeb6a14f7a40a87154ab98dd76bf043656321c533121d6bd6e9f515cf3`,
source revision `918fe468dbaae80bcdaf975c1b368023f2578ead`, amd64.
That source includes [qwen3next.cpp](https://github.com/ggml-org/llama.cpp/blob/918fe468dbaae80bcdaf975c1b368023f2578ead/src/models/qwen3next.cpp).
Source presence makes it a sensible first compatibility candidate; it is not proof the
downloaded split model loads, renders its template or generates successfully. No newer
engine, paid service, runtime installation or Docker pull is requested.

## Fixed scope

`qualify_coder_next.py` requires the exact owner receipt hash and its complete four-file
specification, rejects extra/partial files in the dedicated model directory, and rehashes
the existing shard bytes once before loading. It uses the qualified historical Session
container implementation unchanged. The old engine/client/source/runtime pins are retained.

- Keep both pause flags set and at least 40 GiB reserve plus 6 GiB headroom throughout.
- Acquire the existing worker lock. A durable `coder-tools/coder-68-once` marker prevents
  repeating this trial. No auto-retry, budget reset or automatic alternate engine follows.
- Require at least 128 GiB available RAM before a 96 GiB, no-swap engine starts. Reuse the
  existing 16-core cpuset, 2048 context, one slot and small 128-token batch/microbatch.
- Bind only the dedicated four-shard directory read-only. Non-root container, read-only
  root filesystem, dropped capabilities, no new privileges and bounded temporary storage
  use the existing inspected isolation profile. No application/repository/ledger mount.
- Engine network is `none`, no published port. The pinned existing Node client has only
  that engine's network namespace. `--pull=never`; absent images stop during preflight.
- Allow normal startup warmup and up to 600 seconds for health readiness. Inspect the
  exposed chat template and retain a hash. Startup success alone is not the final result.
- Submit exactly one synthetic chat request, max 32 output tokens, temperature 0 and seed 1,
  constrained to `{"status":"READY"}`. Require HTTP 200, one complete assistant choice,
  exact schema value, normal stop and a positive completion count within the bound.
- The tiny schema exercise checks the template/chat/schema transport and some actual
  model computation. It measures no coding skill, factual accuracy, native tool selection,
  reviewer precision or useful long-context performance. Its sampler is a smoke-test
  configuration, not a new task-generation default.
- Save request/response, props, container isolation/state and bounded tail logs. HTTP
  responses are size-limited, request waiting checks pause/disk/time guards, and cleanup
  verifies ownership before removing only current test containers. A cleanup or final
  guard failure invalidates an otherwise successful smoke.

Only the test's model requests are bounded here; this does not alter the independent
Ibis owner service or establish global scheduling across that service. Do not send
concurrent owner inference during this isolated measurement if timing is being compared.

Run the package-free lab tests, then use a bounded user systemd service for the smoke:

```bash
python3 -B -m unittest discover -s scripts/model-lab -p 'test_*.py' -v
python3 -B -u scripts/model-lab/qualify_coder_next.py --base "$HOME/llm-benchmark.r4fQz399"
```

The supplied launch block uses a new isolated checkout. It does not merge the draft PR or
modify the production checkout. The service survives laptop disconnection; a systemd stop
or SIGTERM requests cleanup, and the marker/receipt remain for inspection. Uncatchable
termination/host failure may require inspecting the specifically named test containers;
never use broad Docker prune or remove the running assistant as cleanup.

`compatibility_smoke_passed` records the narrow exercise. `passed` additionally requires
verified owned cleanup and final guards. `models_evaluated` becomes true when the one
model request is attempted; `model_qualified`, `automatic_coding_enabled` and
`production_services_changed` stay false. A preflight failure may occur before a receipt
directory exists. Any missing receipt, failed attempt or spent marker is inspected before
another action; never relabel a smoke result as broad readiness.

After a successful smoke, separately register fresh coding tasks and review calibration
with an explicit budget, appropriate runtime/model settings, untouched evaluation data
and independent behavioral checks. Keep both pauses and CK-15/16/19 open.
