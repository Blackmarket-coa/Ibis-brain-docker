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
    scoped = value.get("stage") == "aider-scoped-application-receipt-offline"
    expected_cases = application.SCOPED_FIXTURES if scoped else application.FIXTURES
    if (value.get("stage") not in ("aider-application-receipt-offline", "aider-scoped-application-receipt-offline") or value.get("passed") is not True
            or value.get("models_evaluated") is not False or value.get("owned_containers_cleaned") is not True
            or value.get("worker_connected") is not False or value.get("automatic_coding_enabled") is not False
            or value.get("image") != reuse.IMAGE or value.get("adapter_sha256") != expected_adapter
            or value.get("files", {}).get("aider_adapter.py") != expected_adapter):
        raise ValueError("Expected a successful offline application receipt for this exact adapter/image")
    entries = value.get("fixtures", [])
    if (not isinstance(entries, list) or len(entries) != len(expected_cases)
            or {e.get("host", {}).get("fixture") for e in entries} != set(expected_cases)):
        raise ValueError("The required qualified application cases are incomplete")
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
    if scoped:
        kernel = value.get("kernel_probe", {})
        if (kernel.get("selected_write_succeeded") is not True or kernel.get("other_write_rejected") is not True
                or kernel.get("models_evaluated") is not False or kernel.get("all_source_unchanged") is not True):
            raise ValueError("Scoped component lacks the independent kernel probe")
        probe = reuse.read_artifact(root, "kernel-probe/receipt.json")
        if sha(probe) != value["files"].get("kernel-probe/receipt.json") or json.loads(probe) != kernel:
            raise ValueError("Kernel probe receipt changed")
    return {"path": str(path), "sha256": sha(raw), "adapter_sha256": expected_adapter,
            "image": reuse.IMAGE, "models_evaluated": False, "fixture_count": len(expected_cases)}


KERNEL_SCRIPT = r"""
const fs = require('node:fs');
const key = '/work/keys.mjs';
fs.writeFileSync(key, fs.readFileSync(key));
let rejected = false;
try { fs.writeFileSync('/work/inventory.mjs', 'this write must fail'); }
catch (error) { if (error.code !== 'EROFS') throw error; rejected = true; }
if (!rejected) throw new Error('Read-only source accepted a write');
console.log(JSON.stringify({selected_write_succeeded: true, other_write_rejected: true, code: 'EROFS'}));
"""


def kernel_probe(session, directory):
    import subprocess as sp
    directory.mkdir(); root = directory / "source"; root.mkdir()
    for name, text in BASELINE.items(): (root / name).write_text(text)
    mounts = {"/work": (str(root), False), "/work/keys.mjs": (str(root / "keys.mjs"), True)}
    options = []
    for target, (source, writable) in mounts.items():
        options += ["--mount", f"type=bind,src={source},dst={target}" + ("" if writable else ",readonly")]
    identifier = session.create("kernel-probe", isolation.NODE, options, ["node", "-e", KERNEL_SCRIPT], mounts=mounts)
    process = None
    try:
        with (directory / "stdout.log").open("wb") as out, (directory / "stderr.log").open("wb") as err:
            process = sp.Popen(["docker", "start", "--attach", identifier], stdout=out, stderr=err)
            session.wait(process, 60)
        state = json.loads(isolation.docker("inspect", identifier))[0]["State"]
        result = json.loads((directory / "stdout.log").read_text())
        if (state["Running"] or state.get("OOMKilled") or state["ExitCode"] != 0
                or result != {"selected_write_succeeded": True, "other_write_rejected": True, "code": "EROFS"}
                or any(file_bytes(root, name) != text.encode() for name, text in BASELINE.items())):
            raise ValueError("Independent kernel scope proof failed")
        result.update(models_evaluated=False, all_source_unchanged=True)
        (directory / "receipt.json").write_text(json.dumps(result, indent=2))
        print("PASS: trusted kernel probe can write selected file and rejects other-file write", flush=True)
        return result
    finally:
        isolation.docker("stop", "-t", "3", identifier)
        if process is not None and process.poll() is None:
            process.kill(); process.wait(timeout=5)


def scope_probes(base, work, image, script):
    directory = work / "scope-probes"; directory.mkdir()
    session = isolation.Session(base, directory, owner="coder-stage-scope-54-" + work.name.rsplit(".", 1)[-1])
    result = {"passed": False, "models_evaluated": False}
    try:
        for kind in ("scoped-positive", "scoped-reject"):
            selected = directory / kind; selected.mkdir(); root = selected / "source"; root.mkdir()
            for name, text in BASELINE.items(): (root / name).write_text(text)
            receipt = qualify_aider.run_adapter(session, image, root, selected / "state", script,
                kind, fixture=kind, writable_file="keys.mjs")
            result[kind] = application.verify_fixture(kind, receipt, root)
        result["kernel"] = kernel_probe(session, directory / "kernel-probe")
        result["passed"] = True
    finally:
        session.close()
        result["owned_containers_cleaned"] = True
        (directory / "receipt.json").write_text(json.dumps(result, indent=2))
    print("PASS: Aider context, declared edits and kernel scopes agree; no model call", flush=True)
    return result
