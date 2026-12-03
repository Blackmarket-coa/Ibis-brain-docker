"""Small native-tool evaluation protocol; never grants shell or editing access."""
import argparse
import json
import logging
import os
from pathlib import Path
import re
import sys

import serena_probe as probe

MARKER = "BMC_NAV_RESULT "


def tools(include_source_search=False):
    result = []
    for name in sorted(probe.TOOLS):
        properties = {"relative_path": {"type": "string", "description": "Exact approved source filename"}}
        if name != "get_symbols_overview":
            properties["name"] = {"type": "string", "description": "Exact symbol name"}
        result.append({"type": "function", "function": {"name": name,
            "description": {"get_symbols_overview": "List symbols in a source file",
                "find_symbol": "Find a symbol, including its exact source body; empty means absent",
                "find_referencing_symbols": "Find callers of a symbol in approved source files"}[name],
            "parameters": {"type": "object", "properties": properties,
                           "required": list(properties), "additionalProperties": False}}})
    if include_source_search:
        result.append({"type":"function","function":{"name":"search_source",
            "description":"Search the approved, secret-scanned source snapshot for the exact target symbol name; returns revision-bound citations.",
            "parameters":{"type":"object","properties":{"query":{"type":"string",
                "description":"Exact target symbol name from the user request, without patterns or extra words"}},
                "required":["query"],"additionalProperties":False}}})
    return result


def arguments(tool, args, language):
    expected = {"relative_path"} if tool == "get_symbols_overview" else {"relative_path", "name"}
    if tool not in probe.TOOLS or not isinstance(args, dict) or set(args) != expected:
        raise ValueError("Unknown tool or invalid argument fields")
    if not isinstance(args["relative_path"], str) or args["relative_path"] not in probe.SOURCES[language]:
        raise ValueError("Source path is outside the approved fixture")
    if "name" in args and (not isinstance(args["name"], str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,79}", args["name"])):
        raise ValueError("Invalid exact symbol name")
    return args


def tool_calls(choice, language, include_source_search=False):
    message = choice.get("message", {})
    calls = message.get("tool_calls")
    if (choice.get("finish_reason") != "tool_calls" or not isinstance(calls, list)
            or not 1 <= len(calls) <= (4 if include_source_search else 3) or message.get("role") != "assistant"):
        raise ValueError("Expected bounded structured native tool calls")
    seen = set()
    result = []
    for call in calls:
        identifier = call.get("id")
        if (call.get("type") != "function" or not isinstance(identifier, str)
                or not 1 <= len(identifier) <= 160 or identifier in seen):
            raise ValueError("Missing or duplicate native call ID")
        seen.add(identifier)
        function = call.get("function", {})
        raw = function.get("arguments")
        if not isinstance(raw, str) or len(raw) > 2000:
            raise ValueError("Missing or oversized JSON arguments")
        args = json.loads(raw)
        if include_source_search and function.get("name")=="search_source":
            if (not isinstance(args,dict) or set(args)!={"query"} or not isinstance(args["query"],str)
                    or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,79}",args["query"])):
                raise ValueError("Expected an exact bounded source query")
        else:
            args = arguments(function.get("name"), args, language)
        result.append((identifier, function["name"], args))
    return result


def verify_answer(choice, history, language, missing, sources=None):
    if choice.get("finish_reason") != "stop" or choice.get("message", {}).get("tool_calls"):
        raise ValueError("Incomplete final answer")
    raw = choice["message"].get("content")
    if not isinstance(raw, str) or len(raw) > 4000:
        raise ValueError("Missing bounded final JSON")
    answer = json.loads(raw)
    sources = probe.SOURCES if sources is None else sources
    pricing, checkout = sources[language]
    target = "BMC_symbol_that_does_not_exist" if missing else "shipping_fee"
    expected = {"symbol": target, "exists": not missing, "source_path": pricing,
                "body": None if missing else sources[language][pricing].strip(),
                "callers": [] if missing else [{"name": "checkout_total", "path": checkout}]}
    if not isinstance(answer, dict) or type(answer.get("exists")) is not bool or answer != expected:
        fields = [key for key in expected if not isinstance(answer, dict) or answer.get(key) != expected[key]]
        if not isinstance(answer, dict) or set(answer) != set(expected) or type(answer.get("exists")) is not bool:
            fields.append("JSON schema")
        raise ValueError("Final answer differs from independent fixture truth; fields: " + ", ".join(fields))
    selected = [h for h in history if h["args"] == {"relative_path": pricing, "name": target}]
    symbols = [h["result"] for h in selected if h["tool"] == "find_symbol"]
    if not symbols:
        raise ValueError("Answer has no actual target-symbol retrieval")
    if missing:
        if any(result not in ({}, []) for result in symbols):
            raise ValueError("Missing-symbol evidence is not empty")
    else:
        if not any(isinstance(result, list) and len(result) == 1
                   and result[0].get("body") == expected["body"]
                   and result[0].get("relative_path") == pricing for result in symbols):
            raise ValueError("Body lacks matching actual tool evidence")
        references = [h["result"] for h in selected if h["tool"] == "find_referencing_symbols"]
        if not any(isinstance(r, dict) and checkout in r
                   and any(c.get("name_path") == "checkout_total" for c in r[checkout].get("Function", []))
                   for r in references):
            raise ValueError("Caller lacks matching actual tool evidence")
    return answer


def read_source_bundle(path,language):
    raw=path.read_bytes()
    if len(raw)>131072:raise ValueError("Source bundle exceeds its budget")
    bundle=json.loads(raw)
    if (not isinstance(bundle,dict) or set(bundle)!={"language","files"} or bundle["language"]!=language
            or not isinstance(bundle["files"],dict) or set(bundle["files"])!=set(probe.SOURCES[language])
            or any(not isinstance(text,str) or len(text.encode())>65536 or "\x00" in text for text in bundle["files"].values())):
        raise ValueError("Unexpected approved source bundle")
    return bundle["files"]


def serve(work, language, source_bundle=None):
    os.environ["SERENA_USAGE_REPORTING"] = "false"
    from serena.agent import SerenaAgent
    from serena.config.serena_config import SerenaConfig
    import serena_runtime
    runtime = serena_runtime.installed_runtime()
    project = work / language
    project.mkdir(parents=True)
    files = probe.SOURCES[language]
    if source_bundle is not None:
        files=read_source_bundle(source_bundle,language)
    for name, content in files.items():
        (project / name).write_text(content)
    (project / ".serena").mkdir()
    (project / ".serena/project.yml").write_text(json.dumps({"project_name": "bmc-model-" + language,
        "language_servers": [language], "read_only": True, "ignore_all_files_in_gitignore": False,
        "ignored_paths": [], "fixed_tools": sorted(probe.TOOLS)}))
    if language == "typescript":
        (project / "tsconfig.json").write_text(json.dumps({"compilerOptions": {"strict": True,
            "target": "ES2020", "module": "commonjs"}, "include": ["*.ts"]}))
    config = SerenaConfig(web_dashboard=False, web_dashboard_open_on_launch=False, gui_log_window=False,
        fixed_tools=sorted(probe.TOOLS), base_modes=[], default_modes=[], token_count_estimator="CHAR_COUNT",
        tool_timeout=90, trusted_project_path_patterns=[], default_max_tool_answer_chars=8000, log_level=logging.WARNING)
    agent = SerenaAgent(str(project), serena_config=config)
    try:
        if set(agent.get_active_tool_names()) != probe.TOOLS:
            raise ValueError("Unexpected exposed tool set")
        gateway = probe.NavigationGateway(agent, project, files)
        def emit(value):
            print(MARKER + json.dumps(value, separators=(",", ":")), flush=True)
        emit({"ready": True, "runtime": runtime, "source_hashes": gateway.files})
        while True:
            line = sys.stdin.readline(12001)
            if not line:
                break
            if len(line) > 12000 or not line.endswith("\n"):
                raise ValueError("Oversized protocol input")
            packet = json.loads(line)
            if packet == {"stop": True}:
                if any((project / name).read_text() != content for name, content in files.items()):
                    raise ValueError("Source bytes changed")
                emit({"stopped": True, "source_unchanged": True})
                return
            if set(packet) != {"id", "tool", "args"}:
                raise ValueError("Invalid tool packet")
            args = arguments(packet["tool"], packet["args"], language)
            result = gateway.call(packet["tool"], args["relative_path"], args.get("name"))
            emit({"id": packet["id"], "result": result})
    finally:
        agent.on_shutdown(timeout=10)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--language", choices=tuple(probe.SOURCES), required=True)
    parser.add_argument("--source-bundle",type=Path)
    options = parser.parse_args()
    serve(options.work, options.language,options.source_bundle)
