"""Qualify pinned Serena navigation against synthetic Python and TypeScript only."""
import argparse
import hashlib
import json
import logging
import os
from pathlib import Path
import re

TOOLS = frozenset(("get_symbols_overview", "find_symbol", "find_referencing_symbols"))
SOURCES = {
    "python": {
        "pricing.py": "def shipping_fee(quantity: int) -> int:\n    return quantity * 3\n",
        "checkout.py": "from pricing import shipping_fee\n\ndef checkout_total(quantity: int) -> int:\n    return 20 + shipping_fee(quantity)\n",
    },
    "typescript": {
        "pricing.ts": "export function shipping_fee(quantity: number): number {\n  return quantity * 3;\n}\n",
        "checkout.ts": "import { shipping_fee } from './pricing';\n\nexport function checkout_total(quantity: number): number {\n  return 20 + shipping_fee(quantity);\n}\n",
    },
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class NavigationGateway:
    """Trusted scope check before handing any path to Serena; no shell/edit tools."""
    def __init__(self, agent, root, files):
        self.agent = agent
        self.root = Path(root).resolve(strict=True)
        self.files = {p: digest(self.root / p) for p in files}
        self.active = True

    def call(self, tool, relative_path, name=None):
        if not self.active:
            raise ValueError("Navigation source authority withdrawn")
        if tool not in TOOLS or tool not in self.agent.get_active_tool_names():
            raise ValueError("Tool is outside the read-only navigation allowlist")
        if not isinstance(relative_path, str) or relative_path not in self.files:
            raise ValueError("Source path is outside the approved snapshot")
        for name_in_snapshot, expected in self.files.items():
            path = self.root / name_in_snapshot
            if path.is_symlink() or not path.resolve().is_relative_to(self.root) or digest(path) != expected:
                raise ValueError("Approved navigation snapshot changed")
        args = {"relative_path": relative_path, "max_answer_chars": 8000}
        if tool == "get_symbols_overview":
            if name is not None:
                raise ValueError("Overview does not accept a symbol name")
            args["depth"] = 1
        else:
            if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_/]{0,99}", name):
                raise ValueError("Expected a bounded exact symbol name")
            args["name_path_pattern" if tool == "find_symbol" else "name_path"] = name
            if tool == "find_symbol":
                args.update(include_body=True, max_matches=5)
        raw = self.agent.execute_task(lambda: self.agent.get_tool_by_name(tool).apply(**args),
                                      name="BMC-read-only-fixture", timeout=90)
        if not isinstance(raw, str) or len(raw) > 8000:
            raise ValueError("Navigation response exceeds the trusted result budget")
        result = json.loads(raw)
        def check_paths(value):
            if isinstance(value, dict):
                for key, item in value.items():
                    if key in ("relative_path", "relativePath") and (not isinstance(item, str) or item not in self.files):
                        raise ValueError("Navigation returned an unapproved source path")
                    if key.endswith((".py", ".ts")) and key not in self.files:
                        raise ValueError("Navigation returned an unapproved reference path")
                    check_paths(item)
            elif isinstance(value, list):
                for item in value:
                    check_paths(item)
        check_paths(result)
        return result


def qualify(root, language):
    os.environ["SERENA_USAGE_REPORTING"] = "false"
    # Imports stay inside the isolated environment; this file's guard tests use no Serena dependency.
    from serena.agent import SerenaAgent
    from serena.config.serena_config import SerenaConfig

    project = Path(root) / language
    project.mkdir(parents=True, exist_ok=True)
    files = SOURCES[language]
    for name, text in files.items():
        (project / name).write_text(text)
    config_dir = project / ".serena"
    config_dir.mkdir(exist_ok=True)
    config = {"project_name": "bmc-synthetic-" + language, "language_servers": [language],
              "read_only": True, "ignore_all_files_in_gitignore": False, "ignored_paths": [],
              "fixed_tools": sorted(TOOLS)}
    (config_dir / "project.yml").write_text(json.dumps(config))
    if language == "typescript":
        (project / "tsconfig.json").write_text(json.dumps({"compilerOptions": {"strict": True, "target": "ES2020", "module": "commonjs"}, "include": ["*.ts"]}))
    cfg = SerenaConfig(web_dashboard=False, web_dashboard_open_on_launch=False, gui_log_window=False,
                       fixed_tools=sorted(TOOLS), base_modes=[], default_modes=[],
                       token_count_estimator="CHAR_COUNT", tool_timeout=90,
                       trusted_project_path_patterns=[], default_max_tool_answer_chars=8000,
                       log_level=logging.WARNING)
    agent = SerenaAgent(str(project), serena_config=cfg)
    try:
        if set(agent.get_active_tool_names()) != TOOLS:
            raise ValueError("Serena exposed unexpected tools")
        gateway = NavigationGateway(agent, project, files)
        pricing, checkout = list(files)
        overview = gateway.call("get_symbols_overview", pricing)
        symbol = gateway.call("find_symbol", pricing, "shipping_fee")
        references = gateway.call("find_referencing_symbols", pricing, "shipping_fee")
        missing = gateway.call("find_symbol", pricing, "BMC_symbol_that_does_not_exist")
        if overview != {"Function": ["shipping_fee"]} or not isinstance(symbol, list) or len(symbol) != 1:
            raise ValueError("Expected symbol was not found")
        found = symbol[0]
        if (found.get("name_path"), found.get("relative_path"), found.get("body")) != ("shipping_fee", pricing, files[pricing].strip()):
            raise ValueError("Symbol location or body differs from the approved fixture")
        if (not isinstance(references, dict) or set(references) != {checkout}
                or {r.get("name_path") for r in references[checkout].get("Function", [])} != {"checkout_total"}):
            raise ValueError("Cross-file caller was not found")
        if missing not in ({}, []):
            raise ValueError("Nonexistent symbol produced a nonempty answer")
        denied = 0
        for tool, path, name in (("execute_shell_command", pricing, None), ("replace_symbol_body", pricing, None),
                                 ("find_symbol", "../excluded/private.py", "private"),
                                 ("find_symbol", "/etc/passwd", "private")):
            try:
                gateway.call(tool, path, name)
            except ValueError:
                denied += 1
            else:
                raise ValueError("Unapproved tool or path reached navigation")
        original = (project / pricing).read_bytes()
        (project / pricing).write_bytes(original + b"\n")
        try:
            try:
                gateway.call("get_symbols_overview", pricing)
            except ValueError:
                denied += 1
            else:
                raise ValueError("Changed snapshot was accepted")
        finally:
            (project / pricing).write_bytes(original)
        gateway.active = False
        try:
            gateway.call("get_symbols_overview", pricing)
        except ValueError:
            denied += 1
        else:
            raise ValueError("Withdrawn source authority was accepted")
        if any((project / name).read_text() != text for name, text in files.items()):
            raise ValueError("Read-only source content changed")
        return {"language": language, "tools": sorted(TOOLS), "overview": overview, "symbol": symbol,
                "references": references, "missing": missing, "rejections": denied,
                "source_hashes": {p: digest(project / p) for p in files}, "source_unchanged": True}
    finally:
        agent.on_shutdown(timeout=10)


def main():
    import serena_runtime
    runtime = serena_runtime.installed_runtime()
    parser = argparse.ArgumentParser()
    parser.add_argument("--work", type=Path, required=True)
    args = parser.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)
    results = []
    for language in SOURCES:
        result = qualify(args.work / "projects", language)
        results.append(result)
        print("PASS:", language, "symbol, cross-file caller, missing symbol and six scope/staleness rejections", flush=True)
    from importlib.metadata import version
    (args.work / "navigation-receipt.json").write_text(json.dumps({"serena": version("serena-agent"), "runtime": runtime,
        "models_evaluated": False, "worker_connected": False, "projects": results}, indent=2) + "\n")
    print("=== SERENA NAVIGATION FIXTURES PASS ===", flush=True)


if __name__ == "__main__":
    main()
