# Versioned source and secret gate — CODER-45

**Fedora result:** CODER-45 passed with Ibis commit `340d71aaf9b668d345cf1a7b51db6b1747af38e9`, including 41 unit checks and all eight native-tool acceptance groups. Manifest: `/home/blackmarket/llm-benchmark.r4fQz399/coder-tools/source-gate.ene2s761/manifest.json`. Coding remains paused. Next: [connect the gate to actual Qwen navigation](GATED_NAVIGATION.md). Preparation details below are retained as history.

CODER-44 passed actual Qwen native navigation for four present/missing symbol cases on Fedora. Its receipt is `coder-tools/model-tools.qk_j7tk5/manifest.json`. Coding remains paused. This next stage qualifies the source-release gate that must precede future model context or retrieval, using the already-qualified ripgrep 16.0.0 and Gitleaks 8.30.1 binaries. It downloads no model or package and does not run inference.

## Contract

A trusted owner scope names the exact ordinary source-code files, revision and SHA-256 values. The gate requires explicit active authority and `encrypted=false`; missing, protected or unknown classification is rejected before source reads or tool execution. A model cannot provide or rewrite this policy. The fixture scope is synthetic, and its revision labels are explicitly `synthetic-r1`/`synthetic-r2`, not fabricated Git commit IDs. Real-repository authority and Git revision binding require later integration acceptance.

Every approved path component is opened with no symlink following; only regular bounded UTF-8 text is accepted. A dedicated copy contains only the allowlisted files. Gitleaks scans that exact copy with the standard rules plus a deterministic fake-secret rule, full redaction, an explicit trusted configuration and inline source allow-comments disabled. Findings, tool errors or malformed output block source release. The temporary raw scanner report is removed; retained scanner evidence contains sanitized finding metadata and output hashes.

After a clean scan, ripgrep searches only the approved files using literal arguments, never a model-generated shell command. Each returned excerpt must equal its cited source line and include the query. Context includes the scope, exact revision and policy/scan/tool binding. Unchanged queries reuse the accepted scan; permission, revision and source hashes are rechecked before and after retrieval. A stale, deleted, replaced, withdrawn or protected source rejects retrieval and removes the gate's local source copy. A changed clean revision requires fresh preparation and scanning.

This is an isolated pre-model gate. It does not yet enforce cancellation of an already-running model or deletion from every downstream transcript/store, qualify prompt-injection resistance, establish vulnerability-free code, integrate with the active worker, or satisfy dependency/static/dynamic security checks. The raw synthetic input fixtures remain as test evidence; discarded source copies are unlinked, with no forensic-erasure claim. Protected source content is never supplied to the tools. Normal source-code engineering for owner-approved applications is distinct from excluded member communications.

## Acceptance

The native-tool exercise requires:

- Cited clean source, one scan reused for multiple queries and a genuinely empty missing query.
- Source edits rejected before search and the scanned copy discarded.
- A fresh revision rescanned; withdrawn authority and protected reclassification invalidate existing copies.
- Protected/unknown initial classifications rejected before scanning, plus symlink rejection before scanning excluded content.
- The real Gitleaks finding blocks retrieval and leaves no secret-bearing approved copy.
- The deterministic secret and excluded-content sentinels are absent from emitted context and tool artifacts.

Forty-one local tool/unit checks passed, including scanner failure, malformed/unredacted findings, fabricated excerpts, stale/deleted inputs, directory/file symlinks, FIFOs, tampered copies and authority changes during a scan. A local exercise using the actual pinned native binaries passed all eight acceptance groups. Those tests did not execute Docker. The Fedora run must independently inspect and qualify the requested network, user, root-filesystem, mount and resource constraints.

## Run

From a pinned Ibis checkout:

```bash
python3 -B -m unittest discover -s scripts/coder-tools -p 'test_*.py' -v
python3 -u scripts/coder-tools/qualify_source_gate.py --base "$HOME/llm-benchmark.r4fQz399"
```

The launcher requires both coding pause files, the 40 GiB reserve and the completed CODER-42 foundation manifest. It verifies the binary hashes against that manifest, copies only those binaries into its own directory and reuses the pinned Node runtime image. A dedicated lock rejects a competing qualification run. Each tool container has no network or published port, a read-only root, the owner's non-root identity, dropped capabilities, two CPUs, 2 GiB memory/no swap and bounded processes/tmpfs. Mounts contain only copied tools, approved synthetic source, the trusted scan rule and dedicated outputs. Actual constraints are inspected before startup. No real repository, model, task ledger, production directory or Docker socket is mounted.

Containers are removed with ownership checks; failed attempts and sanitized evidence remain. Only after all eight groups and cleanup succeed does `manifest.json` record `source-secret-gate-fixtures` and print `CODER-45 PASS`. It records `models_evaluated=false`, `worker_connected=false` and `automatic_coding_enabled=false`. Model/worker integration and broader readiness still require their own evidence.
