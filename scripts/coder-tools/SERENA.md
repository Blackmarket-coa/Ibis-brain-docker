# Serena navigation qualification — CODER-43

CODER-42 passed on Fedora: pinned ripgrep/Gitleaks/Promptfoo installation, source-selection, redacted synthetic-secret detection and positive/negative evaluator fixtures. Its receipt is `/home/blackmarket/llm-benchmark.r4fQz399/coder-tools/foundation.hi1t6jqq/manifest.json`. Coding remains paused. Those Echo-provider checks did not evaluate Qwen.

This next stage builds a separate Serena environment and exercises real symbol/reference operations with synthetic Python and TypeScript. It does not install packages in WebUI or application environments, start a persistent service, mount a repository, connect Serena to Ibis, or call a model.

## Selected environment

- Serena 2.1.0 official wheel: SHA-256 `cc6ae542c39b4de5d98cdf35a4ceb0b551f316c5f22e9d0f0b0c5f35d6b95d87`.
- uv 0.13.12 official Linux x86-64 wheel: SHA-256 `b474962e22ab0a1ee00921698763df427e944c166e27b0699c7f87db4dc80f7a`.
- Python Debian-bookworm image: `python@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64`.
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

Before runtime, the installer copies prefetched language-server assets into its own writable task state. Both a cold process and a restarted process then run with Docker networking disabled, a read-only root, non-root identity, dropped capabilities, two CPUs, 2 GiB memory/no swap and a 256-process limit. Only dedicated task state/results are mounted. No host Docker socket, real repository or production mount is permitted. The inspected isolation settings are saved with each run.

Serena's startup usage reporting is explicitly disabled with `SERENA_USAGE_REPORTING=false`; dashboards and GUI windows are disabled. `UV_OFFLINE=1`, disabled managed Python downloads and npm offline mode complement the network boundary. The query interface exposes exactly `get_symbols_overview`, `find_symbol` and `find_referencing_symbols`, with bounded outputs.

## Acceptance and limits

For each language, the real tool must locate the exact function body/location, find its caller in a different file, and return no result for a nonexistent symbol. The trusted wrapper rejects shell/edit tools, path escape, absolute paths, a changed snapshot and withdrawn source authority before tool execution. Approved source bytes must remain unchanged. Pure guard tests additionally reject symlink replacement, unapproved output paths, oversized results, missing/altered receipts and widened container access. Rejected requests use only synthetic values; this is not full protected-content pipeline acceptance.

Sixteen local guard tests passed, including CODER-42's eight tests. Actual Serena 2.1.0 with the selected language-server versions passed both Python and TypeScript navigation checks locally, including a repeat with uv 0.13.12, offline package settings and usage reporting disabled. Docker image construction/isolation checks still require the Fedora run.

Success prints `CODER-43 PASS` and writes `coder-tools/serena-current.txt` pointing to the manifest. It records `worker_connected=false`, `models_evaluated=false` and `automatic_coding_enabled=false`. This qualifies a small read-only navigation fixture, not all repository languages, the MCP network/protocol interface, model tool selection, broad code-edit correctness or unattended coding readiness. Next evaluate actual local-model use, versioned retrieval, security checks and difficult held-out repository tasks before integration/promotion.

Primary sources:

- https://pypi.org/project/serena-agent/2.1.0/
- https://github.com/oraios/serena/releases/tag/v2.1.0
- https://pypi.org/project/uv/0.13.12/
- https://github.com/oraios/serena/blob/v2.1.0/src/serena/agent.py
- https://github.com/oraios/serena/blob/v2.1.0/src/solidlsp/language_servers/pyright_server.py
- https://github.com/oraios/serena/blob/v2.1.0/src/solidlsp/language_servers/typescript_language_server.py
