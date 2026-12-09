# CODER-74: fresh asynchronous cache, baseline versus guidance

## Scope and fixed budget

Use the existing Next Q4_K_M weights, exact existing llama.cpp engine, publisher sampler,
seed 1, 8192 context, 3072 output-token cap and original 16 physical CPU allocation. Compare
one fresh-context author request using only the new cache contract/source with one request
that additionally includes the human-authored reasoning guidance. No repairs, model review,
seed search, fallback, weight training, installs or downloads. The single difference between
request packets is the guided system-message addition; source, task, schema and sampler match.
Cache_prompt=false and separate two-message contexts are retained. Arm order is fixed baseline
then guided, so this small pilot is descriptive, not a causal/statistical model ranking.

Bind the completed CODER-73 diagnostic receipt, exact SHA-256
`0fac6ab21e1359ce38615901064f836f828ce5f2002262e8a10e79a3c05b18ac`, its saved lineage and
reference/candidate report artifacts. Old scores and spent budgets are preserved. The new
trial uses coder-74-once under the existing worker lock. Do not reset it after a failure.

This is a new synthetic package in a related identity/concurrency family. It measures transfer
from disclosed guidance, not unseen-family or real-repository qualification. One guided pass
would still need maintainer review, unrelated fresh tasks and repeated repository evaluations.
Both coding pauses and CK-15/16/19 remain open regardless of the result.

## Public task and independent acceptance

The public API is FreshCache(load), read(owner,name), invalidate(owner,name) and
refresh(owner,name), implemented in the single fresh-cache.mjs file. The trusted loader returns
a promise for a string or rejects. Exact string-pair identity, pending coalescing, preservation
of cached values on failure, invalidation during pending work and isolation of late old results
are explicit requirements. All input characters are meaningful. Empty string is a valid loaded
value and must differ from absence. Input owner/name strings themselves must be nonempty.

The model receives the complete contract, buggy baseline and explicit runtime capabilities.
Only standard JavaScript primitives including Map, Promise and JSON are available to candidate
code; imports, TextDecoder, timers, dynamic evaluation, process/global APIs, dependencies and
I/O are excluded. The host controls the loader and all resolution/rejection order. No old failed
candidate, test result, verifier code, reference solution or mutation is included in either
request. Guidance is the middle sections of CODING_REASONING_GUIDE.md, from Before proposing
an edit up to Next comparison. The status/future-experiment prose is excluded. This exact
excerpt and the raw source/complete messages pass the existing real source/secret gate before
transport serialization. Byte equality and existing line/size limits are enforced.

Eight host-side groups are fixed before generation:

| Group | Required behavior |
| --- | --- |
| validation | Reject invalid pair components in all methods before load or mutation |
| basic_refresh | Absence, successful publication, visible old value during refresh, new loads after settlement, empty values and invalidation |
| coalescing | One underlying load for matching concurrent requests |
| identity | Independent exact pairs including delimiters, NUL, percent text, meaningful whitespace and Unicode |
| failure_retry | Shared failure, old value preservation and successful later retry |
| invalidate_pending | Detach an old load while allowing its original callers to settle |
| late_cleanup | An old success or failure cannot erase a newer pending operation |
| repeated_invalidation | Late older results cannot overwrite the newest cached generation |

The independent oracle remains on the host and is never mounted in the candidate container.
It does not import the reference implementation. The trusted reference must pass all groups.
The buggy baseline must fail. Four deliberate wrong implementations must fail their intended
groups: NUL-key collision, stale publication, cleanup that clears newer work, and missing
coalescing. Any control failure stops before model loading. These controls run in the same
invocation as the two-arm pilot, avoiding a separate installation or inference step.

Both model outputs are generated and frozen **before either candidate is graded**. No outcome
from arm 1 can be fed into arm 2. Each response has one approved complete file, bounded source
and direct forbidden-API checks. A malformed/truncated/out-of-scope answer is recorded as that
arm's invalid candidate, never repaired. Infrastructure failure stops the invocation rather
than silently consuming another attempt. Persist requests, responses, effective samplers,
source-gate bindings, actual files/diffs, host reports, token usage and elapsed times.

## Runtime and result interpretation

The new protocol adapter loads one module and rejects imports. Candidate construction and
synchronous method invocation have VM deadlines; trusted operation waits have deadlines, with
an outer host protocol deadline and owned-container stop for a stuck runtime. VM isolation is
not a security boundary. Actual Docker containment remains network=none, read-only candidate
and runner mounts, non-root, no privileges/capabilities, 512 MiB memory and 2 CPU per test
runtime, plus the existing inspected Session restrictions. Only the owned model engine and
HTTP client share a private network namespace; no host ports or production sources are used.

The model is loaded once lazily after controls/prompts pass and reused for the two sequential
requests. Retain exact shard verification, 128 GiB available RAM before the 96 GiB engine,
40 GiB disk reserve plus 6 GiB headroom, one generation at a time and the existing 45-minute
internal session budget. Use a 50-minute outer user-service timeout. The owner assistant and
all production services remain untouched. Cleanup or final pause/source/receipt/oracle guards
invalidate success.

comparison_completed distinguishes a finished comparison from task success. Root passed=true
requires the guided candidate to pass all eight groups, real bounded model usage, successful
owned cleanup and final guards; it never sets model_qualified or automatic_coding_enabled.
Baseline success and guided success are recorded separately. A baseline pass/guided failure
is a regression signal; two passes show no measured correctness gain on this task. Two failures
retain their actual distinct outcomes. No finite group score is proof of universal correctness.
There is no private held-out sequence in this pilot: do not label it held-out acceptance.

## Local validation and server execution

The local lab suite includes actual Node runs of the reference, buggy baseline and four
mutations, plus invocation-loop deadlines and import rejection. Additional checks cover
packet differences, actual SourceGate release, source/secret limits, output scope, both outputs
before grading, spent markers, exact audit provenance, transport bounds, effective engine
configuration and cleanup/final-guard failure. Model and scanner responses in unit tests are
fixtures; Fedora uses the existing real model and Gitleaks components. No hosted CI is requested
or claimed. The README records the final passing local test count.

```bash
python3 -B -m unittest discover -s scripts/model-lab -p 'test_*.py' -q
python3 -B -u scripts/model-lab/compare_fresh_cache.py --base "$HOME/llm-benchmark.r4fQz399"
```

Fedora execution is pending. Do not rerun CODER-72/73 or acquire another model for this stage.
