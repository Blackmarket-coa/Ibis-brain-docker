# Actual Qwen native navigation evaluation — CODER-44

**Fedora result:** CODER-44 passed all four cases using corrected Ibis commit `35d7b6edb20974bc9b76a2dbadce638e0c2cf6aa`. Manifest: `/home/blackmarket/llm-benchmark.r4fQz399/coder-tools/model-tools.qk_j7tk5/manifest.json`. Thirty harness checks passed, followed by actual native function/body/caller and missing-symbol retrieval for both Python and TypeScript. The first attempt below is retained as diagnostic history. Coding remains paused. Next: [source-version and secret-gate qualification](SOURCE_GATE.md).

CODER-43 passed on Fedora. Its manifest is `/home/blackmarket/llm-benchmark.r4fQz399/coder-tools/serena.3a16g2_c/manifest.json`; cold and restarted Python/TypeScript navigation and isolation checks passed. The qualified image is reused without a rebuild. Coding remains paused.

This experiment asks the actual verified Qwen3-Coder-30B-A3B-Instruct Q8_0 model to use `get_symbols_overview`, `find_symbol` and `find_referencing_symbols` through native function schemas. It uses the pinned llama.cpp engine with Jinja tool template support. There is no textual/XML tool-call fallback.

## Acceptance

For Python and TypeScript separately:

1. Ask for a synthetic function's exact source body and cross-file caller. Require actual matching `find_symbol` and `find_referencing_symbols` results before accepting the answer.
2. Ask for a nonexistent function. Require an actual empty retrieval for that exact name and a final answer acknowledging absence.

Every call is executed by a real Serena process through the qualified read-only gateway; the model receives no canned tool responses. Each language gets a fresh navigation process. Outputs must match independent fixture truth, including exact source bodies and caller paths. Native IDs/arguments, tool results, model requests/responses, usage/timings, source hashes, container isolation and final source preservation are retained. Answers without retrieval, wrong targets, invented fields, truncated responses, unexpected tools/paths and excess calls/rounds cannot pass.

This is a four-case wiring and grounding test on simple synthetic source. It is not a difficult/held-out coding benchmark, prompt-injection acceptance, complete security qualification, evaluation of Promptfoo against a model, or proof of general tool-use reliability. A failure is retained for diagnosis; the harness never replaces a model answer with a passing one.

### First Fedora attempt and clarified output contract

The first attempt at `coder-tools/model-tools.5yqf_td6` passed the Python present-symbol case using actual native calls and grounded source/caller evidence. For the missing-symbol case, Qwen called `find_symbol` with the exact requested filename/name, received `[]` and correctly answered `exists=false`, `body=null`, `callers=[]`. Its `source_path=null` differed from the evaluator's expected searched filename. The original prompt did not define that field's meaning for absence, so this was an underspecified output contract, not evidence of an invented symbol or failed retrieval. The attempt stopped and did not establish CODER-44 acceptance; TypeScript was not reached.

The retry explicitly defines `source_path` as the relative filename searched, including when no symbol is found. Expected fixture values and retrieval requirements are unchanged. Validation now reports mismatched field names, and a regression replays the captured null-path answer, rejects an incorrect searched filename, and accepts the explicit contract only with actual matching empty retrieval. The original attempt is retained. Re-run all four cases under the clarified prompt and keep the new receipt separate.

## Scope and execution

Run from a pinned reviewed checkout:

```bash
python3 -B -m unittest discover -s scripts/coder-tools -p 'test_*.py' -v
python3 -u scripts/coder-tools/qualify_model_tools.py --base "$HOME/llm-benchmark.r4fQz399"
```

The experiment requires the CODER-43 manifest and matching cold/restart receipts, both coding pause files, the existing worker's exclusive generation lock, the 40 GiB disk reserve and already-present engine/Node images. It verifies the existing model's full SHA-256 rather than downloading it. It does not read or alter the task ledger, enable workers, mount real repositories, push, merge or deploy.

The temporary inference engine uses the same 16 physical cores, 48 GiB memory/no swap, one slot and 8,192-token context as the bounded coder baseline. It has no network or published port; a restricted Node client joins only its network namespace to reach the loopback HTTP listener. Each Serena process has no network, a read-only root, the owner's unprivileged identity, two CPUs, 2 GiB memory/no swap and dedicated state plus one read-only trusted protocol script. Actual Docker identities, mounts, health-check disabling and constraints are inspected before startup. Usage reporting and managed Python downloads remain disabled; runtime package settings are offline.

The service is bounded to 45 minutes and each HTTP request to approximately ten minutes. There are at most five model turns/eight calls per case. Generated code is never executed: only the three read-only operations are exposed. Temporary containers are removed with ownership checks, including after failures/SIGTERM. Logs/attempts remain available. `manifest.json` and `CODER-44 PASS` appear only after all four cases, source checks and container cleanup succeed. No worker connection or coding promotion occurs.

## Preparation evidence

Thirty local tool tests passed, including the captured missing-symbol field mismatch and rejection of correct-looking answers without tool evidence, absent caller evidence, wrong missing-symbol targets, fabricated fields, non-boolean status, text masquerading as a call, duplicate native IDs, extra arguments and escaped paths. The actual offline Serena bridge was exercised locally for Python and TypeScript with cross-file references and source-preserving shutdown. Those bridge checks used a trusted test controller; no local Qwen result is claimed. Actual Qwen generation and Docker execution require the Fedora CODER-44 run.

After a pass, continue source-versioned retrieval, security integration, excluded-content tests and difficult repeated coding evaluations before broader worker integration. Correct inherited sidecar health checks separately after verifying endpoint contracts.

Engine reference: https://github.com/ggml-org/llama.cpp/blob/918fe468d/tools/server/README.md
