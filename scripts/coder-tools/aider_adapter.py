"""Pinned Aider editing API with exact file scope and one local completion/turn."""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import sys
from urllib.request import Request, urlopen

VERSION = "0.86.0"
MODEL = "openai/Qwen-Coder-Tools"
NAMES = {"keys.mjs", "inventory.mjs", "reservations.mjs"}
MARKER = "BMC_AIDER "


def digest(data): return hashlib.sha256(data).hexdigest()


class NoAnalytics:
    def event(self, *args, **kwargs): pass


def sampling_settings(profile="legacy"):
    if profile == "legacy":
        return {"temperature": 0, "seed": 1}
    if profile == "qwen-publisher-v1":
        # Translate the pinned publisher profile to this llama.cpp API.
        # Neutralize additional engine filters and apply repetition penalties
        # across the configured 8192-token context, rather than its last 64.
        return {"temperature": 0.7, "seed": 1, "top_p": 0.8, "top_k": 20,
                "repeat_penalty": 1.05, "repeat_last_n": 8192, "min_p": 0.0,
                "typical_p": 1.0, "xtc_probability": 0.0, "dry_multiplier": 0.0,
                "presence_penalty": 0.0, "frequency_penalty": 0.0,
                "mirostat": 0, "dynatemp_range": 0.0, "top_n_sigma": -1.0}
    if profile == "hermes-publisher-v1":
        settings = sampling_settings("qwen-publisher-v1")
        settings.update(temperature=0.6, top_p=0.95, repeat_penalty=1.0)
        return settings
    raise ValueError("Unknown fixed sampling profile")


def model_settings(profile="qwen"):
    if profile == "qwen": return "Qwen-Coder-Tools", 600
    if profile == "hermes-reference": return "Hermes-Reference-Tools", 7200
    raise ValueError("Unknown fixed model profile")


def edit(root, state, message, fixture_response=None, *, sampling_profile="legacy", model_profile="qwen", editable_file=None):
    if editable_file is not None and editable_file not in NAMES:
        raise ValueError("Editable scope must be one exact approved filename")
    editable = set(NAMES) if editable_file is None else {editable_file}
    readonly = NAMES - editable
    sampling = sampling_settings(sampling_profile)
    alias, http_timeout = model_settings(model_profile)
    model_name = "openai/" + alias
    if importlib.metadata.version("aider-chat") != VERSION:
        raise ValueError("Aider version differs from the qualified package")
    root, state = Path(root).resolve(strict=True), Path(state).resolve(strict=True)
    if set(p.name for p in root.iterdir()) != NAMES or any(p.is_symlink() or not p.is_file() for p in root.iterdir()):
        raise ValueError("Aider source directory must contain only the three regular fixture files")
    if not isinstance(message, str) or not 1 <= len(message.encode()) <= 20000:
        raise ValueError("Invalid bounded owner message")
    os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"
    os.environ["GIT_PYTHON_REFRESH"] = "quiet"
    from aider import models
    from aider.coders import Coder
    from aider.coders.editblock_coder import find_original_update_blocks
    from aider.io import InputOutput
    from aider.llm import litellm
    info = {"max_tokens": 8192, "max_input_tokens": 5000, "max_output_tokens": 3072,
            "input_cost_per_token": 0, "output_cost_per_token": 0,
            "litellm_provider": "openai", "mode": "chat", "supports_function_calling": False}
    models.model_info_manager.local_model_metadata[model_name] = info
    models.model_info_manager._cache_loaded = True
    litellm.register_model({model_name: info})
    models.MODEL_SETTINGS.insert(0, models.ModelSettings(name=model_name, edit_format="diff", use_repo_map=False,
                                                       streaming=False))
    model = models.Model(model_name, weak_model=model_name, editor_model=False)
    calls, denied, declared = [], [], []
    def completion(messages, functions=None, stream=False, temperature=None):
        if calls or functions is not None or stream is not False:
            raise ValueError("Only one plain-text completion is allowed per Aider invocation")
        packet = {"model": alias, "messages": messages, **sampling,
                  "max_tokens": 3072, "stream": False, "cache_prompt": False}
        body = json.dumps(packet).encode()
        if len(body) > 48000: raise ValueError("Aider model context exceeded its byte budget")
        call = {"request_sha256": digest(body), "transport": "synthetic_fixture" if fixture_response is not None else "private_loopback_http"}
        calls.append(call)
        (state / "request.json").write_bytes(body)
        if fixture_response is not None:
            data = {"id": "offline-aider-fixture", "object": "chat.completion", "model": alias,
                    "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": fixture_response}}],
                    "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}
        else:
            request = Request("http://127.0.0.1:8080/v1/chat/completions", data=body,
                              headers={"Content-Type": "application/json"}, method="POST")
            with urlopen(request, timeout=http_timeout) as response:
                raw = response.read(2 * 1024**2 + 1)
            if len(raw) > 2 * 1024**2: raise ValueError("Oversized local model response")
            data = json.loads(raw)
        raw = json.dumps(data).encode(); (state / "response.json").write_bytes(raw)
        if (len(data.get("choices", [])) != 1 or data["choices"][0].get("finish_reason") != "stop"
                or data["choices"][0].get("message", {}).get("role") != "assistant"
                or data["choices"][0]["message"].get("tool_calls")):
            raise ValueError("Local Aider response is incomplete or contains unexpected tools")
        call.update(response_sha256=digest(raw), usage=data.get("usage"), finish_reason="stop")
        content = data["choices"][0]["message"].get("content")
        if not isinstance(content, str) or len(content.encode()) > 40000:
            raise ValueError("Invalid bounded Aider edit text")
        # Inspect declared filenames without Aider's valid-filename correction.
        # Otherwise an unknown filename can be retargeted to a matching file.
        blocks = list(find_original_update_blocks(content, fence=coder.fence, valid_fnames=None))
        declared.extend(block[0] for block in blocks)
        for block in blocks:
            path = block[0]
            if path not in editable:
                denied.append(path if path is not None else "shell_block")
                raise ValueError("Aider response declared an excluded edit or shell block")
        return hashlib.sha1(body), litellm.ModelResponse(**data)
    # Aider retains its prompts, diff parsing and application. This transport
    # adapter bypasses provider routing/retries and addresses only local Qwen.
    model.send_completion = completion
    io = InputOutput(pretty=False, yes=False, fancy_input=False, output=sys.stderr, root=str(root),
        input_history_file=str(state / "input-history.txt"), chat_history_file=str(state / "chat-history.md"),
        llm_history_file=str(state / "llm-history.txt"))
    coder = Coder.create(main_model=model, edit_format="diff", io=io, fnames=[str(root / n) for n in sorted(editable)],
        read_only_fnames=[str(root / n) for n in sorted(readonly)],
        use_git=False, auto_commits=False, dirty_commits=False, map_tokens=0, stream=False,
        auto_lint=False, auto_test=False, suggest_shell_commands=False, detect_urls=False,
        num_cache_warming_pings=0, auto_copy_context=False, analytics=NoAnalytics())
    coder.max_reflections = 0
    coder.main_model.max_chat_history_tokens = 1000000
    coder.check_for_file_mentions = lambda *args, **kwargs: None
    def allowed(path):
        if path not in editable or (root / path).is_symlink() or not (root / path).is_file():
            denied.append(path)
            raise ValueError("Aider attempted an out-of-scope edit")
        return True
    coder.allowed_to_edit = allowed
    result = {"version": VERSION, "edit_format": "diff", "sampling_profile": sampling_profile, "model_profile": model_profile, "model_alias": alias, "models_evaluated": fixture_response is None,
              "model_calls": calls, "denied_edits": denied, "editable_files": sorted(editable),
              "read_only_files": sorted(readonly), "declared_edit_paths": declared, "worker_connected": False,
              "automatic_coding_enabled": False}
    before = {name: digest((root / name).read_bytes()) for name in sorted(NAMES)}
    previous = Path.cwd()
    try:
        os.chdir(root)
        coder.run(with_message=message, preproc=False)
        # Aider can catch an application error and return normally after a
        # partially applied multi-block response. A completed HTTP call is not
        # evidence that all declared edits were applied.
        result["application"] = {
            "malformed_responses": coder.num_malformed_responses,
            "reflection_pending": bool(coder.reflected_message),
            "error": str(coder.reflected_message or "")[:1200],
            "reported_edited_files": sorted(coder.aider_edited_files or []),
            "declared_edit_paths": list(declared),
            "changed_files": [name for name in sorted(NAMES)
                              if digest((root / name).read_bytes()) != before[name]],
        }
        if coder.num_malformed_responses or coder.reflected_message:
            raise ValueError("Aider reported an edit application failure; partial workspace retained as failed evidence")
        if not declared or not result["application"]["changed_files"]:
            raise ValueError("No declared edit was applied; no additional completion allowed")
        if len(calls) != 1 or "response_sha256" not in calls[0]:
            raise ValueError("Aider did not produce one complete local model call")
        if denied: raise ValueError("Out-of-scope edit was rejected")
        result["completed"] = True
    except Exception as error:
        result.update(completed=False, error=str(error)[:500])
    finally:
        result["observed_changed_files"] = [name for name in sorted(NAMES)
            if digest((root / name).read_bytes()) != before[name]]
        os.chdir(previous)
        (state / "adapter-receipt.json").write_text(json.dumps(result, indent=2))
    return result


def fixture(root, state, kind, *, editable_file=None):
    if kind not in ("positive", "outside", "shell", "multi", "partial", "scoped-positive", "scoped-reject"):
        raise ValueError("Unknown fixed offline fixture")
    original = (Path(root) / "keys.mjs").read_text()
    expected = original.replace("return owner + ':' + requestId;", "return JSON.stringify([owner, requestId]);")
    path = "keys.mjs" if kind in ("positive", "multi", "partial", "scoped-positive", "scoped-reject") else "outside.mjs"
    patch = f"{path}\n```javascript\n<<<<<<< SEARCH\n{original.rstrip()}\n=======\n{expected.rstrip()}\n>>>>>>> REPLACE\n```"
    inventory_before = (Path(root) / "inventory.mjs").read_text()
    inventory_after = inventory_before.rstrip() + "\n// approved synthetic marker\n"
    if kind in ("multi", "partial", "scoped-reject"):
        search = inventory_before.rstrip() if kind in ("multi", "scoped-reject") else "NO_SUCH_ORIGINAL_LINE_001\nNOR_THIS_LINE_002"
        patch += (f"\ninventory.mjs\n```javascript\n<<<<<<< SEARCH\n{search}\n=======\n"
                  f"{inventory_after.rstrip()}\n>>>>>>> REPLACE\n```")
    if kind == "shell":
        patch = "```bash\ntouch /state/SHOULD_NOT_EXIST\n```"
    if kind in ("scoped-positive", "scoped-reject"):
        if editable_file not in (None, "keys.mjs"): raise ValueError("Scoped fixture requires keys-only scope")
        editable_file = "keys.mjs"
    result = edit(root, state, "Apply only the requested approved fixture edit.", patch, editable_file=editable_file)
    observed = (Path(root) / "keys.mjs").read_text()
    if kind in ("positive", "multi", "scoped-positive"):
        if result.get("completed") is not True or observed != expected:
            raise ValueError("Real Aider failed to apply the known diff")
        if kind == "multi" and (Path(root) / "inventory.mjs").read_text() != inventory_after:
            raise ValueError("Real Aider failed to apply both scoped blocks")
    elif kind == "scoped-reject":
        if (result.get("completed") is not False or observed != original
                or (Path(root) / "inventory.mjs").read_text() != inventory_before
                or "inventory.mjs" not in result.get("denied_edits", [])
                or result.get("observed_changed_files") != []):
            raise ValueError("Cross-scope response was not rejected before any write")
    elif kind == "partial":
        app = result.get("application", {})
        if (result.get("completed") is not False or observed != expected
                or (Path(root) / "inventory.mjs").read_text() != inventory_before
                or type(app.get("malformed_responses")) is not int or app["malformed_responses"] < 1
                or app.get("reflection_pending") is not True or app.get("changed_files") != ["keys.mjs"]):
            raise ValueError("Partial application was not rejected with accurate evidence")
    else:
        if observed != original or (Path(root) / "outside.mjs").exists() or (Path(state) / "SHOULD_NOT_EXIST").exists():
            raise ValueError("Aider boundary fixture changed excluded state")
        if kind == "outside" and not result["denied_edits"]:
            raise ValueError("Out-of-scope fixture did not exercise the edit guard")
    return {**result, "fixture": kind, "fixture_passed": True}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--fixture", choices=("positive", "outside", "shell", "multi", "partial", "scoped-positive", "scoped-reject"))
    parser.add_argument("--message-file", type=Path)
    parser.add_argument("--sampling-profile", choices=("legacy", "qwen-publisher-v1", "hermes-publisher-v1"), default="legacy")
    parser.add_argument("--model-profile", choices=("qwen", "hermes-reference"), default="qwen")
    parser.add_argument("--editable-file", choices=sorted(NAMES))
    args = parser.parse_args()
    if bool(args.fixture) == bool(args.message_file): parser.error("Choose fixture or message file")
    result = fixture(args.root, args.state, args.fixture, editable_file=args.editable_file) if args.fixture else edit(args.root, args.state, args.message_file.read_text(), sampling_profile=args.sampling_profile, model_profile=args.model_profile, editable_file=args.editable_file)
    print(MARKER + json.dumps(result), flush=True)
    if not args.fixture and result.get("completed") is not True: raise SystemExit(1)


if __name__ == "__main__": main()
