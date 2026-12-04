"""Bind the Fedora-qualified adapter and prove one-file kernel write scopes."""
import json
from pathlib import Path

import aider_adapter
import qualify_aider
import qualify_aider_application as application
import qualify_model_tools as isolation
import qualify_sampling_comparison as reuse
from reservation_benchmark import BASELINE
from source_gate import file_bytes, sha


def qualified_application(base, path):
    root = path.parent
    if path.name != "manifest.json" or not root.is_relative_to(base / "coder-tools"):
        raise ValueError("Application receipt is outside coder-tools")
    raw = reuse.read_artifact(root, "manifest.json"); value = json.loads(raw)
    expected_adapter = sha(Path(aider_adapter.__file__).read_bytes())
    if (value.get("stage") != "aider-application-receipt-offline" or value.get("passed") is not True
            or value.get("models_evaluated") is not False or value.get("owned_containers_cleaned") is not True
            or value.get("worker_connected") is not False or value.get("automatic_coding_enabled") is not False
            or value.get("image") != reuse.IMAGE or value.get("adapter_sha256") != expected_adapter
            or value.get("files", {}).get("aider_adapter.py") != expected_adapter):
        raise ValueError("Expected the successful CODER-53 receipt for this exact adapter/image")
    entries = value.get("fixtures", [])
    if (not isinstance(entries, list) or len(entries) != 5
            or {e.get("host", {}).get("fixture") for e in entries} != set(application.FIXTURES)):
        raise ValueError("The five qualified application cases are incomplete")
    names = ["aider_adapter.py"]
    for entry in entries:
        kind = entry["host"]["fixture"]
        if entry["host"].get("host_files_verified") is not True or entry["host"].get("models_evaluated") is not False:
            raise ValueError("Application host checks were not established")
        names.extend(kind + "/source/" + name for name in BASELINE)
        names.extend(kind + "/state/" + name for name in ("request.json", "response.json", "adapter-receipt.json"))
    for name in names:
        if sha(reuse.read_artifact(root, name)) != value["files"].get(name):
            raise ValueError("Qualified application artifact changed: " + name)
    for entry in entries:
        kind = entry["host"]["fixture"]; receipt = entry["receipt"]
        application.verify_fixture(kind, receipt, root / kind / "source")
        call = receipt["model_calls"][0]
        for field, file in (("request_sha256", "request.json"), ("response_sha256", "response.json")):
            if call.get(field) != sha(reuse.read_artifact(root, kind + "/state/" + file)):
                raise ValueError("Application fixture transport hashes differ")
    return {"path": str(path), "sha256": sha(raw), "adapter_sha256": expected_adapter,
            "image": reuse.IMAGE, "models_evaluated": False, "fixture_count": 5}


def scope_probes(base, work, image, script):
    directory = work / "scope-probes"; directory.mkdir()
    session = isolation.Session(base, directory, owner="coder-stage-scope-54-" + work.name.rsplit(".", 1)[-1])
    result = {"passed": False, "models_evaluated": False}
    try:
        positive = directory / "positive"; positive.mkdir(); root = positive / "source"; root.mkdir()
        for name, text in BASELINE.items(): (root / name).write_text(text)
        receipt = qualify_aider.run_adapter(session, image, root, positive / "state", script,
            "positive", fixture="positive", writable_file="keys.mjs")
        result["positive"] = application.verify_fixture("positive", receipt, root)
        negative = directory / "readonly"; negative.mkdir(); root = negative / "source"; root.mkdir()
        for name, text in BASELINE.items(): (root / name).write_text(text)
        rejected = False
        try:
            # The fixed positive completion tries keys.mjs while only inventory
            # is writable. Aider may report both paths; bytes/OS rejection decide.
            qualify_aider.run_adapter(session, image, root, negative / "state", script,
                "readonly", fixture="positive", writable_file="inventory.mjs")
        except ValueError:
            rejected = True
        receipt = json.loads(reuse.read_artifact(directory, "readonly/state/adapter-receipt.json"))
        app = receipt.get("application", {})
        logs = "\n".join(reuse.read_artifact(directory, "readonly/state/" + name).decode(errors="replace")
                         for name in ("stdout.log", "stderr.log"))
        message = (app.get("error", "") + "\n" + receipt.get("error", "") + "\n" + logs).lower()
        calls = receipt.get("model_calls", [])
        if (not rejected or receipt.get("completed") is not False or receipt.get("models_evaluated") is not False
                or app.get("changed_files") != []
                or len(calls) != 1 or calls[0].get("transport") != "synthetic_fixture"
                or not any(word in message for word in ("read-only", "permission denied"))
                or any(file_bytes(root, name) != text.encode() for name, text in BASELINE.items())):
            raise ValueError("One-file read-only denial was not established")
        state = json.loads(isolation.docker("inspect", session.owned[-1]))[0]["State"]
        if state["Running"] or state.get("OOMKilled") or state["ExitCode"] != 1:
            raise ValueError("Read-only fixture did not exit with the expected rejection")
        result["readonly"] = {"rejected": True, "all_source_unchanged": True,
                              "filesystem_denial_observed": True, "models_evaluated": False}
        result["passed"] = True
    finally:
        session.close()
        (directory / "receipt.json").write_text(json.dumps(result, indent=2))
    print("PASS: one-file write scopes and kernel read-only rejection; no model call", flush=True)
    return result
