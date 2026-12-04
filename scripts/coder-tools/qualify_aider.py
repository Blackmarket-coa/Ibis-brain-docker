"""CODER-50: isolated pinned Aider API fixtures, then optional Qwen comparison."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import signal
import subprocess as sp
import tempfile

import aider_adapter
import install_foundation as foundation
import install_serena
import qualify_model_tools as isolation
from reservation_benchmark import BASELINE
from source_gate import file_bytes, sha

BASE = "python@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64"


def validate_packages(scripts):
    manifest = json.loads((scripts / "aider-packages.json").read_text())
    if (manifest.get("aider_version") != aider_adapter.VERSION
            or manifest.get("source_commit") != "a4be6ccd87ebaa59b361f3f028d116ce1761b626"
            or manifest.get("publisher_aider_wheel_sha256") != "386be777c7197494a020337f18c15660fe32a5b4a350123e583bd07ad25365d8"):
        raise ValueError("Aider release differs from the reviewed identity")
    packages = manifest["artifacts"]
    if len(packages) != 120:
        raise ValueError("Unexpected Aider package inventory")
    expected = {}
    for name, item in packages.items():
        if (not re.fullmatch(r"[a-z0-9-]+", name) or not re.fullmatch(r"[0-9A-Za-z.+-]+", item["version"])
                or not re.fullmatch(r"[a-f0-9]{64}", item["sha256"])
                or "/" in item["filename"] or "\\" in item["filename"]
                or not item["filename"].endswith((".whl", ".tar.gz"))):
            raise ValueError("Invalid pinned package")
        if item["filename"].endswith(".tar.gz") and (name, item["version"]) != ("pyperclip", "1.9.0"):
            raise ValueError("Unreviewed source build")
        expected[name] = f'{name}=={item["version"]} --hash=sha256:{item["sha256"]}'
    full = (scripts / "requirements-aider.txt").read_text().splitlines()
    if full != [expected[name] for name in sorted(expected)]:
        raise ValueError("Requirements no longer match the reviewed package hashes")
    bootstrap = (scripts / "requirements-aider-build.txt").read_text().splitlines()
    if bootstrap != [expected[name] for name in ("pip", "setuptools", "wheel")]:
        raise ValueError("Build bootstrap differs from reviewed pins")
    if packages["aider-chat"]["sha256"] != manifest["publisher_aider_wheel_sha256"]:
        raise ValueError("Aider wheel has no publisher hash binding")
    return manifest


def run_adapter(session, image, root, state, script, label, *, fixture=None, message=None, engine=None, sampling_profile="legacy", model_profile="qwen", writable_file=None):
    if writable_file is not None and writable_file not in aider_adapter.NAMES:
        raise ValueError("Writable file must be one exact approved filename")
    sampling = aider_adapter.sampling_settings(sampling_profile)
    alias, http_timeout = aider_adapter.model_settings(model_profile)
    if fixture and (sampling_profile != "legacy" or model_profile != "qwen"):
        raise ValueError("Offline fixtures use the legacy profile")
    if (root.is_symlink() or root.resolve(strict=True) != root or not root.is_relative_to(session.work)
            or set(p.name for p in root.iterdir()) != aider_adapter.NAMES
            or state.exists() or state.is_symlink() or state.parent.resolve(strict=True) != state.parent
            or not state.is_relative_to(session.work)
            or script.is_symlink() or sha(script.read_bytes()) != sha(Path(aider_adapter.__file__).read_bytes())):
        raise ValueError("Aider mounts must be fresh owned state and the exact scoped adapter/source")
    for name in aider_adapter.NAMES: file_bytes(root, name)
    if bool(fixture) == bool(message) or (fixture and engine is not None):
        raise ValueError("Choose one bounded fixture or model edit")
    if not fixture and (engine not in session.owned or message.is_symlink() or not message.is_file()
            or message.resolve(strict=True) != message or not message.is_relative_to(session.work)):
        raise ValueError("Model edit requires an owned engine and owned regular message file")
    source_before = {name: sha(file_bytes(root, name)) for name in aider_adapter.NAMES}
    state.mkdir()
    mounts = {"/work": (str(root), False), "/state": (str(state), True), "/runner.py": (str(script), False)}
    for name in sorted(aider_adapter.NAMES):
        mounts["/work/" + name] = (str(root / name), writable_file is None or name == writable_file)
    arguments = ["-B", "/runner.py", "--root", "/work", "--state", "/state"]
    if fixture:
        arguments += ["--fixture", fixture]
    else:
        mounts["/message.txt"] = (str(message), False)
        arguments += ["--message-file", "/message.txt", "--sampling-profile", sampling_profile, "--model-profile", model_profile]
    if writable_file is not None: arguments += ["--editable-file", writable_file]
    options = []
    for target, (source, writable) in mounts.items():
        options += ["--mount", f"type=bind,src={source},dst={target}" + ("" if writable else ",readonly")]
    identifier = session.create(label, image, options, arguments,
        mounts=mounts, network="none" if engine is None else "container:" + engine, memory=2 * 1024**3, cpus=2)
    process = None
    with (state / "stdout.log").open("wb") as out, (state / "stderr.log").open("wb") as err:
        try:
            process = sp.Popen(["docker", "start", "--attach", identifier], stdout=out, stderr=err)
            session.wait(process, 120 if fixture else http_timeout + 20)
            state_info = json.loads(isolation.docker("inspect", identifier))[0]["State"]
            if state_info["Running"] or state_info.get("OOMKilled") or state_info["ExitCode"] != 0:
                raise ValueError("Aider runtime did not exit cleanly")
        finally:
            isolation.docker("stop", "-t", "3", identifier)
            if process is not None and process.poll() is None:
                try: process.wait(timeout=10)
                except sp.TimeoutExpired: process.kill(); process.wait(timeout=5)
    lines = [line[len(aider_adapter.MARKER):] for line in (state / "stdout.log").read_text().splitlines()
             if line.startswith(aider_adapter.MARKER)]
    if len(lines) != 1: raise ValueError("Expected one Aider receipt")
    receipt = json.loads(lines[0])
    if (receipt.get("version") != aider_adapter.VERSION or receipt.get("edit_format") != "diff"
            or receipt.get("worker_connected") is not False or receipt.get("automatic_coding_enabled") is not False
            or len(receipt.get("model_calls", [])) != 1
            or receipt["model_calls"][0].get("finish_reason") != "stop"):
        raise ValueError("Aider receipt differs from the qualified adapter")
    editable = sorted(aider_adapter.NAMES if writable_file is None else {writable_file})
    if (receipt.get("editable_files") != editable
            or receipt.get("read_only_files") != sorted(aider_adapter.NAMES - set(editable))):
        raise ValueError("Aider API context scope differs from the requested write scope")
    call = receipt["model_calls"][0]
    if (call.get("request_sha256") != sha((state / "request.json").read_bytes())
            or call.get("response_sha256") != sha((state / "response.json").read_bytes())
            or call.get("transport") != ("synthetic_fixture" if fixture else "private_loopback_http")):
        raise ValueError("Aider transport receipt does not match the retained artifacts")
    request = json.loads((state / "request.json").read_text())
    if (receipt.get("sampling_profile") != sampling_profile
            or any(type(request.get(k)) is not type(v) or request[k] != v for k, v in sampling.items())
            or receipt.get("model_profile") != model_profile or receipt.get("model_alias") != alias
            or request.get("model") != alias or request.get("max_tokens") != 3072):
        raise ValueError("Aider sampler request differs from its declared profile")
    if receipt.get("completed") is True:
        application = receipt.get("application", {})
        if (type(application.get("malformed_responses")) is not int or application["malformed_responses"] != 0
                or application.get("reflection_pending") is not False
                or not application.get("declared_edit_paths") or not application.get("changed_files")
                or any(name not in aider_adapter.NAMES for name in
                       [*application["declared_edit_paths"], *application["changed_files"]])):
            raise ValueError("Aider completion lacks successful edit-application evidence")
    if fixture:
        if receipt.get("fixture") != fixture or receipt.get("fixture_passed") is not True or receipt.get("models_evaluated") is not False:
            raise ValueError("Aider offline fixture did not pass")
    elif receipt.get("completed") is not True or receipt.get("models_evaluated") is not True or receipt.get("denied_edits"):
        raise ValueError("Actual Aider edit did not complete within its scope")
    if writable_file is not None:
        application = receipt.get("application", {})
        changed = sorted(name for name in aider_adapter.NAMES if sha(file_bytes(root, name)) != source_before[name])
        if (any(name != writable_file for name in changed)
                or receipt.get("observed_changed_files") != changed
                or any(name != writable_file for name in application.get("changed_files", []))):
            raise ValueError("Adapter changed a file outside its stage scope or reported inconsistent changes")
        declarations = [*receipt.get("declared_edit_paths", []), *application.get("declared_edit_paths", [])]
        if any(name != writable_file for name in declarations):
            # The negative offline fixture must retain its forbidden declaration
            # as evidence of rejection. It is not a successful model edit.
            expected_denial = (fixture == "scoped-reject" and writable_file == "keys.mjs"
                and receipt.get("completed") is False and receipt.get("models_evaluated") is False
                and receipt.get("denied_edits") == ["inventory.mjs"]
                and receipt.get("declared_edit_paths") == ["keys.mjs", "inventory.mjs"]
                and application.get("declared_edit_paths") == receipt["declared_edit_paths"]
                and application.get("changed_files", []) == [] and changed == [])
            if not expected_denial:
                raise ValueError("Adapter addressed a file outside its stage scope")
    return receipt


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--prior-receipt", type=Path)
    parser.add_argument("--evaluate-model", action="store_true")
    options = parser.parse_args()
    if options.evaluate_model and options.prior_receipt is None: parser.error("Model comparison requires the prior qualification receipt")
    if os.getuid() != 1001 or os.getgid() != 1001: raise ValueError("This pinned image profile expects the owner identity 1001:1001")
    base = options.base.resolve(strict=True); foundation.guard(base)
    scripts = Path(__file__).resolve().parent
    packages = validate_packages(scripts)
    with (base / "fbm-coder-19/worker.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        work = Path(tempfile.mkdtemp(prefix="aider-adapter.", dir=base / "coder-tools"))
        print("=== CODER-50: pinned isolated Aider editing adapter ===", flush=True)
        print("Evidence:", work, flush=True)
        context = work / "build"; context.mkdir()
        for name in ("Dockerfile.aider", "requirements-aider.txt", "requirements-aider-build.txt", "aider-packages.json"):
            (context / name).write_bytes((scripts / name).read_bytes())
        script = work / "aider_adapter.py"; script.write_bytes((scripts / "aider_adapter.py").read_bytes())
        result = {"stage": "aider-adapter-qualification", "passed": False, "tool_qualified": False,
            "models_evaluated": False, "worker_connected": False, "automatic_coding_enabled": False,
            "packages": packages, "python_base": BASE}
        session = None
        try:
            install_serena.watch(["docker", "pull", "--platform=linux/amd64", BASE], work / "pull.log", base,
                                 "Downloading pinned Python 3.12 base", timeout=600)
            image_tag = "bmc-coder-aider-50:" + work.name.replace(".", "-")
            buildx = sp.run(["docker", "buildx", "version"], capture_output=True, timeout=20).returncode == 0
            builder = ["docker", "buildx", "build", "--load", "--progress=plain"] if buildx else ["docker", "build"]
            install_serena.watch([*builder, "--pull=false",
                "--platform=linux/amd64", "--label", "bmc.owner=coder-aider-50", "--memory=4g", "--memory-swap=4g",
                "--cpu-period=100000", "--cpu-quota=200000", "--iidfile", str(work / "image-id.txt"),
                "-t", image_tag, "-f", str(context / "Dockerfile.aider"), str(context)],
                work / "build.log", base, "Building isolated Aider environment", timeout=1800)
            image = (work / "image-id.txt").read_text().strip()
            if not re.fullmatch(r"sha256:[a-f0-9]{64}", image):
                raise ValueError("Build did not return an immutable image identity")
            info = json.loads(isolation.docker("image", "inspect", image))[0]
            if info["Config"]["User"] != "1001:1001" or info["Config"].get("Labels", {}).get("bmc.owner") != "coder-aider-50":
                raise ValueError("Unexpected built Aider image identity")
            result["image"] = image
            session = isolation.Session(base, work, owner="coder-aider-50")
            receipts = []
            for kind in ("positive", "outside", "shell"):
                directory = work / kind; directory.mkdir()
                root = directory / "source"; root.mkdir()
                for name, source in BASELINE.items(): (root / name).write_text(source)
                receipt = run_adapter(session, image, root, directory / "state", script, kind, fixture=kind)
                receipts.append(receipt)
                print("PASS: real Aider offline", kind, "fixture", flush=True)
            session.close(); session = None
            result.update(tool_qualified=True, offline_fixtures=receipts)
            (work / "tool-receipt.json").write_text(json.dumps({**result, "stage": "aider-offline-edit-fixtures",
                "passed": True, "scope": "Three real Aider fixtures with a synthetic completion; no model evaluated"}, indent=2) + "\n")
            if options.evaluate_model:
                import compare_aider_reservations
                result["comparison"] = compare_aider_reservations.evaluate(base, work, image, script, options.prior_receipt)
                result["models_evaluated"] = result["comparison"].get("models_evaluated") is True
                result["passed"] = result["comparison"].get("passed") is True
            else:
                result["passed"] = True
        except Exception as error:
            result["passed"] = False; result["error"] = str(error)[:1000]
        finally:
            try:
                if session is not None: session.close()
                foundation.guard(base)
                result["owned_containers_cleaned"] = result.get("comparison", {}).get("owned_containers_cleaned", True)
                if result["owned_containers_cleaned"] is not True:
                    raise ValueError("Model comparison container cleanup was not verified")
            except Exception as error:
                result["passed"] = False; result["cleanup_or_guard_error"] = str(error)[:1000]
            result["files"] = {str(p.relative_to(work)): sha(p.read_bytes()) for p in work.rglob("*")
                               if p.is_file() and not p.is_symlink()}
            (work / "manifest.json").write_text(json.dumps(result, indent=2) + "\n")
        print("Manifest:", work / "manifest.json", flush=True)
        print("Coding remains paused. Previous failures and application/production services are unchanged.", flush=True)
        if not result["passed"]: raise SystemExit("CODER-50 FAILED: inspect tool qualification and model comparison separately")
        print("=== CODER-50 PASS: isolated Aider fixtures" + (" and bounded Qwen comparison" if options.evaluate_model else " only; no model evaluated") + " ===", flush=True)


if __name__ == "__main__":
    def stopped(signum, frame): raise InterruptedError("Owner stopped the Aider qualification")
    signal.signal(signal.SIGTERM, stopped)
    main()
