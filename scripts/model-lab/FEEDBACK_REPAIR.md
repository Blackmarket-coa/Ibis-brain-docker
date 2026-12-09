# CODER-72: two test-informed repairs of the saved failed candidate

## Confirmed starting point

CODER-71 reached the model after the context-release correction. Its exact receipt is
`coder-tools/next-released.qkpevrib/manifest.json`, SHA-256
`bf586f27864b649f7b635ba613b5cbf0fe82a4c6a2965e699ace838721bf6f37`.
The owner reported 6/10 development groups passing: keys, conservation, owner_isolation and
sequential_properties failed. The generation stopped normally (1105 completion, 826 prompt,
1931 total tokens, cached=0). Runtime, launcher, cleanup and final guards reported no error;
owned containers were cleaned. The held sequence and expanded candidate audit were not run.

The actual patch validates keys but retains ambiguous colon concatenation. Inventory validation
and a catch/rethrow do not implement an atomic claim: stock is still updated after suspension.
Reservations adds pending/success caches and frozen receipts. That is partial implementation,
not complete contract compliance. CODER-69 and CODER-71 share the same group pass pattern;
this does not establish general model rankings or isolate sampler effects.

## Separate, bounded continuation

`repair_next.py` is a new entry point, not a rerun or reset of a prior trial. It starts from the
exact saved CODER-71 candidate and allows at most two repair completions using **executed
public development violations**. A pass is assisted development on a known, disclosed task.
It cannot be counted as first-attempt success, an unseen-task score, reviewer qualification,
native tool selection or permission to enable an automatic worker.

Before generation, bind the exact receipt, baseline/reference/held-reference and expanded
reference/mutation artifacts, applied source, matching model response, effective sampler and
sequence identities. Reuse those verified controls rather than rerunning setup. Reproduce the
same four failures on the saved candidate using the unchanged runtime and frozen host oracle.
A mismatch or incomplete/runtime report blocks generation. The existing engine and model files
are verified again; no package, image or model download is performed.

Each completion receives the original public contract, complete current source and only the
failed development group names/short public violations. It receives no reference solution,
private test source, random seeds, held sequence results, expanded witnesses or fabricated
example fixes. Raw source and complete message texts pass the existing real Gitleaks/SourceGate
before API serialization. Source limits and authority checks remain unchanged. Request bytes,
responses, applied complete files, incremental diffs, effective sampler and executed reports
are saved independently. No model-written test or success claim controls acceptance.

Keep the same publisher-sampled configuration, JSON schema, seed 1, 3072-token cap, 8192 context,
immutable Q4_K_M shards, existing engine and 16 physical CPU allocation as CODER-71. This changes
the **workflow and feedback**, not model weights. One engine is loaded lazily after the opening
reproduction, then reused for at most two sequential completions. No concurrent generation.
An unchanged/invalid response, transport/runtime error or exhausted budget stops without an
extra call. If development passes, run the bound separate sequence and expanded identity audit
once. Their failure stops without feedback or additional repair. Success awaits maintainer
review and separate fresh-task testing; no model reviewer is used for acceptance.

The durable `coder-tools/coder-72-once` marker prevents duplicate execution. Prior markers and
failures stay intact. Both pause flags, worker lock, 40 GiB reserve plus 6 GiB headroom, 128 GiB
available RAM before the 96 GiB engine, private network namespace, read-only model mounts,
no published ports and verified owned cleanup remain required. Existing Hermes and production
services are untouched. No paid API, hosted CI run, new hardware or weight training is requested.

## Validation and execution

73 local lab tests pass, including 17 new tests for repair budgets, opening reproduction,
complete reports, no-op/invalid edits, withheld checks, development-only feedback, actual source
release, secret/cache/line failures, fixed sampler/schema, exact checkpoint binding, effective
sampler tampering, duplicate markers and cleanup/final-guard failure. Model responses/scans in
unit tests are fixtures; no server/model-quality outcome is claimed from these tests. The engine
load transaction is asserted identical to CODER-71 apart from explanatory logs.

```bash
python3 -B -m unittest discover -s scripts/model-lab -p 'test_*.py' -q
python3 -B -u scripts/model-lab/repair_next.py --base "$HOME/llm-benchmark.r4fQz399"
```

Use the bounded user systemd service with a 50-minute outer timeout; the existing internal
session retains its 45-minute total budget. A disconnect from the journal viewer does not stop
the service. Record both individual repair outcomes and the final receipt. Fedora execution is
pending; CK-15/16/19 and both coding pauses remain open regardless of a known-task pass.
