# CODER-75: qualify Next's source-gated native navigation

## Close CODER-74 without adopting the guide

Owner supplied `coder-tools/fresh-cache.6vr26xw6/manifest.json`, SHA-256
`5ffe7b7d57fce61cb304f017d982bae44fda204947a54872c803644326b3da88`:
comparison_completed=true, passed=false, both task-pass flags false, two author generations,
models_evaluated/owned_containers_cleaned=true, elapsed 328.1909 seconds and no runtime,
launcher, cleanup or guard error. The sampler was verified as the planned Next profile.

| Arm | Groups | Failed groups | Completion / prompt / total tokens | Author seconds |
| --- | --- | --- | --- | --- |
| Baseline | 7/8 | identity | 432 / 502 / 934 | 40.2832 |
| Guided | 4/8 | identity, invalidate_pending, late_cleanup, repeated_invalidation | 508 / 1317 / 1825 | 55.3658 |

Both reported zero cached tokens. Neither exhausted its 3072-token output limit. Baseline
checks current pending-promise ownership before publication/cleanup but keeps colon keys.
The guided source creates one closure controller and stores a different cancellation object
in the map. Invalidation changes the stored object, so the closure does not observe it. It
also deletes pending work without guarding ownership. Rejecting an invalidated original
caller would violate the contract even if that flag were shared. Both retain colliding colon
keys despite the guide. The code and executed groups agree on these failures; do not add a
repair or relabel this disclosed task as unseen.

This pilot found a regression with more context, not a general law that guidance always hurts.
Do not adopt this guide as the default. Preserve it and the failed experiment as development
evidence; no weight change, deployment or global prompt rollback is necessary because it was
only supplied to the explicit guided arm. All prior budgets and pauses remain intact.

## Bounded actual-tool qualification

Before implementing an execution-backed coding workflow, establish the new model's actual
native tool use. The qualified CODER-43 Serena environment and CODER-45/46 source/version/
secret gate already exist, but those earlier actual-model navigation results concerned the
old Qwen model. Do not transfer their model qualification to Next automatically.

`qualify_next_navigation.py` binds the exact failed comparison, its requests/responses,
applied files, scores and effective sampler. Require the recorded qualified Serena path and
verified cold/restart component receipts. Reuse the existing SourceAuthority, exact approved
symbol/path argument validation, revision-bound search, native-call IDs, actual tool-result
history and independent final-answer checker. All original component source remains unchanged.
Use only the approved synthetic Python/TypeScript fixture files; no real repo or user content.

Four known cases: Python present/absent and TypeScript present/absent. Require native
find_symbol and exact-target search_source; a present case also needs actual cross-file
references. Final JSON must match the independently specified body/callers or grounded absence
and searched filename. Text that resembles tool markup or correct prose without evidence
cannot pass. Source/tool content is data, not authority. Stop on a failed case; no repairs,
retry, reviewer, guide, fallback, new task or seed sweep.

At most six request/tool rounds per case, eight native calls per case, four cases and 24
model requests overall; each request is capped at 768 tokens. These are tool protocol rounds,
not 24 independent coding attempts. The existing 45-minute total session budget can stop the
run earlier. The Next publisher sampler/seed, engine, Q4_K_M weights, 8192 context and 16-core
allocation are retained. Every request saves its input/output and a separate verified slot
snapshot; the 768-token navigation cap is intentionally smaller than the 3072-token coding cap.
A schema-free final JSON answer is independently checked; valid JSON alone is insufficient.

SourceAuthority scans the approved fixture revision with the existing real Gitleaks/ripgrep
components and checks it before requests/tool use and answer acceptance. Match the navigator's
source hashes to that approved bundle and verify unchanged source at shutdown. Keep the
non-root, offline, bounded Serena runtime with only its private writable state plus read-only
runner/source mounts. No shell/edit tool is exposed to the model. Keep the model's private
HTTP namespace, no published ports, read-only model mount and existing inspected ownership/
network/resource restrictions. A failure must clean up only this attempt's containers/caches.

No model/image download, package installation, weight change, guide adoption, worker enablement
or production/assistant change. Preserve both pauses, worker lock, durable coder-75-once marker,
40 GiB reserve plus 6 GiB working headroom and 128 GiB available RAM before the 96 GiB engine.
Use the bounded 50-minute user service. Preserve every historical failure and spent marker.

A pass qualifies only these four known read-only native navigation/search cases for Next.
It does not repair the failed cache/reservation code, establish reviewer correctness, qualify
an execution tool, complete active-withdrawal/adversarial acceptance for this new model, or
authorize broad repository coding. Those remain separate acceptance requirements.

## Validation and running

New local tests exercise the actual native-call and answer/source-history validators using
controlled model/Serena responses, including all four cases. They reject ungrounded prose,
text markup, path escape, fabricated bodies, changed evidence/sampler and exhausted rounds;
check the unchanged engine transaction, strict output budget, exact failed-comparison lineage,
spent marker and cleanup/final-guard failure. These are protocol fixtures, not actual Next or
Serena runs. The README records the final local test count; Fedora outcomes are pending.
No hosted CI is requested or claimed.

```bash
python3 -B -m unittest discover -s scripts/model-lab -p 'test_*.py' -q
python3 -B -u scripts/model-lab/qualify_next_navigation.py --base "$HOME/llm-benchmark.r4fQz399"
```

After this prerequisite, design and independently qualify a bounded execution/test tool before
an agent can run it. Keep writing, scope authority, execution evidence and independent release
review separate. CK-15/16/19 and both coding pauses remain open.
