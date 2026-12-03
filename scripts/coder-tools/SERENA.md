# Serena navigation qualification — CODER-43

**Fedora result:** CODER-43 passed using corrected Ibis commit `b5153b9c11de2472671ce14426bd596ccf306d59`. Nineteen guard tests passed, followed by cold and restarted offline Python/TypeScript navigation. Manifest: `/home/blackmarket/llm-benchmark.r4fQz399/coder-tools/serena.3a16g2_c/manifest.json`. Coding remains paused. Next: [actual Qwen native navigation evaluation](MODEL_TOOLS.md). Preparation and initial build diagnosis below are retained as history.

CODER-42 passed on Fedora: pinned ripgrep/Gitleaks/Promptfoo installation, source-selection, redacted synthetic-secret detection and positive/negative evaluator fixtures. Its receipt is `/home/blackmarket/llm-benchmark.r4fQz399/coder-tools/foundation.hi1t6jqq/manifest.json`. Coding remains paused. Those Echo-provider checks did not evaluate Qwen.

This next stage builds a separate Serena environment and exercises real symbol/reference operations with synthetic Python and TypeScript. It does not install packages in WebUI or application environments, start a persistent service, mount a repository, connect Serena to Ibis, or call a model.

## Selected environment

- Serena 2.1.0 official wheel: SHA-256 `cc6ae542c39b4de5d98cdf35a4ceb0b551f316c5f22e9d0f0b0c5f35d6b95d87`.
- uv 0.13.12 official Linux x86-64 wheel: SHA-256 `b474962e22ab0a1ee00921698763df427e944c166e27b0699c7f87db4dc80f7a`.
- Python 3.13 Debian-bookworm image: `python@sha256:f0fa218d5b06f9b9235024fa061cde2cb141f726de52134471053d2d9b5324a3`.
- Node 24.22.3 Debian-bookworm image: `node@sha256:873f586f3794f52281bd039bf02c048a0be08fde619338f9941bad1eb6b34530`.
- `requirements-serena.txt` fixes the 75 Python runtime package versions selected in the local preparation environment. Serena's own selected backends pin Pyright 1.1.403, TypeScript 5.9.3 and typescript-language-server 5.1.3.

Version/digest observations were retrieved from the publishers on December 2, 2026. The wheel licenses are retained. System Git and any needed OS dependencies are resolved inside the separate image build and their actual versions are captured in `system-packages.txt`; their apt resolution is not a claim of a byte-identical future rebuild. The final image ID, pip installation report, Python package metadata/freeze and TypeScript dependency tree are retained. Security qualification of these dependencies is separate; pinning and fixture success do not establish vulnerability-free software.

## Install and run

From a checkout pinned to the reviewed Ibis commit:

```bash
python3 -B -m unittest discover -s scripts/coder-tools -p 'test_*.py' -v
python3 -u scripts/coder-tools/install_serena.py --base "$HOME/llm-benchmark.r4fQz399"
```

The installer requires the completed CODER-42 receipt and both existing coding pause flags. It retains the 40 GiB root reserve and uses a separate install lock. Downloads/image construction need outbound package access but receive no repository, production data or model credentials. It changes no existing service, application dependencies, owner records or pause state. Logs and failed attempts are preserved. Buildx is used with explicit image loading when available, otherwise the normal Docker builder is used. Build commands request bounded build-step resources; the runtime limits below are independently checked from Docker's actual container configuration.

Before runtime, the installer copies prefetched language-server assets into its own writable task state. Both uv tool environments and their executable links are explicitly placed under `/state`, alongside the package caches, so the offline non-root job does not depend on the image builder's home directory. Both a cold process and a restarted process then run with Docker networking disabled, a read-only root, non-root identity, dropped capabilities, two CPUs, 2 GiB memory/no swap and a 256-process limit. Only dedicated task state/results are mounted. No host Docker socket, real repository or production mount is permitted. The inspected isolation settings are saved with each run.

Serena's startup usage reporting is explicitly disabled with `SERENA_USAGE_REPORTING=false`; dashboards and GUI windows are disabled. `UV_OFFLINE=1`, disabled managed Python downloads and npm offline mode complement the network boundary. The query interface exposes exactly `get_symbols_overview`, `find_symbol` and `find_referencing_symbols`, with bounded outputs.

## Acceptance and limits

For each language, the real tool must locate the exact function body/location, find its caller in a different file, and return no result for a nonexistent symbol. The trusted wrapper rejects shell/edit tools, path escape, absolute paths, a changed snapshot and withdrawn source authority before tool execution. Approved source bytes must remain unchanged. Pure guard tests additionally reject symlink replacement, unapproved output paths, oversized results, missing/altered receipts and widened container access. Rejected requests use only synthetic values; this is not full protected-content pipeline acceptance.

### Failed Fedora build and corrected retry

The first Fedora build installed all 75 packages and the TypeScript server, but Pyright prefetch failed: Serena 2.1.0 explicitly invokes uv with `-p 3.13`, whereas the selected image contained Python 3.12. `UV_PYTHON=python3` cannot override that command-line selection. Local testing had access to Python 3.13 and missed the image mismatch. The original failed attempt is `coder-tools/serena.n3d9b6ap/results/build.log`; it is not a successful installation receipt.

The corrected image pins Python 3.13. A runtime contract derives the required interpreter from the installed Serena provider, rejects a mismatched image interpreter, and verifies uv resolves the same version with `--no-python-downloads`. The contract runs before language-server prefetch and again in each offline navigation process; the results are retained in build and navigation receipts. Managed Python downloads remain disabled. Explicit uv tool directories keep the prefetched environment in the state that is seeded into the non-root job.

Nineteen local guard tests passed, including regressions for the original Python 3.12 mismatch, absent interpreter and incompatible uv resolution. All 75 selected runtime packages installed and passed dependency consistency checks under Python 3.13. Actual Serena 2.1.0 with uv 0.13.12 passed Python and TypeScript navigation checks with offline package settings and usage reporting disabled. The subsequent Fedora retry passed the corrected Docker image build, non-root execution and network-disabled cold/restart checks, as recorded above. This establishes bounded navigation; model tool use and general coding readiness remain separate.

Success prints `CODER-43 PASS` and writes `coder-tools/serena-current.txt` pointing to the manifest. It records `worker_connected=false`, `models_evaluated=false` and `automatic_coding_enabled=false`. This qualifies a small read-only navigation fixture, not all repository languages, the MCP network/protocol interface, model tool selection, broad code-edit correctness or unattended coding readiness. Next evaluate actual local-model use, versioned retrieval, security checks and difficult held-out repository tasks before integration/promotion.

Primary sources:

- https://pypi.org/project/serena-agent/2.1.0/
- https://github.com/oraios/serena/releases/tag/v2.1.0
- https://pypi.org/project/uv/0.13.12/
- https://github.com/oraios/serena/blob/v2.1.0/src/serena/agent.py
- https://github.com/oraios/serena/blob/v2.1.0/src/solidlsp/language_servers/pyright_server.py
- https://github.com/oraios/serena/blob/v2.1.0/src/solidlsp/language_servers/typescript_language_server.py
