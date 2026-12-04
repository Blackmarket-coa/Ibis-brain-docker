"""CODER-53: qualify corrected application receipts in the existing image, offline."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import signal
import tempfile

import aider_adapter as adapter
import install_foundation as foundation
import qualify_aider
import qualify_model_tools as isolation
import qualify_sampling_comparison as reuse
from reservation_benchmark import BASELINE
from source_gate import file_bytes, sha

FIXTURES = ("positive", "outside", "shell", "multi", "partial")


def expected_files(kind):
    if kind not in FIXTURES: raise ValueError("Unknown offline application fixture")
    files = dict(BASELINE)
    if kind in ("positive", "multi", "partial"):
        files["keys.mjs"] = files["keys.mjs"].replace("return owner + ':' + requestId;", "return JSON.stringify([owner, requestId]);")
    if kind == "multi":
        files["inventory.mjs"] = files["inventory.mjs"].rstrip() + "\n// approved synthetic marker\n"
    return files


def verify_fixture(kind, receipt, root):
    if (receipt.get("fixture") != kind or receipt.get("fixture_passed") is not True
            or receipt.get("models_evaluated") is not False
            or receipt.get("completed") is not (kind in ("positive", "multi"))
            or len(receipt.get("model_calls", [])) != 1
            or receipt["model_calls"][0].get("transport") != "synthetic_fixture"):
        raise ValueError("Offline receipt differs from the expected application result")
    if {p.name for p in root.iterdir()} != set(BASELINE):
        raise ValueError("Fixture wrote an unexpected source file")
    for name, expected in expected_files(kind).items():
        if file_bytes(root, name) != expected.encode():
            raise ValueError("Host comparison rejected the applied fixture source: " + name)
    if kind == "outside" and "outside.mjs" not in receipt.get("denied_edits", []):
        raise ValueError("Unknown path rejection was not established")
    if kind == "shell" and "shell_block" not in receipt.get("denied_edits", []):
        raise ValueError("Shell rejection was not established")
    if kind == "partial":
        app = receipt.get("application", {})
        if (type(app.get("malformed_responses")) is not int or app["malformed_responses"] < 1
                or app.get("reflection_pending") is not True or app.get("changed_files") != ["keys.mjs"]):
            raise ValueError("Partial receipt did not preserve the application failure")
    return {"fixture": kind, "expected_completed": kind in ("positive", "multi"),
            "host_files_verified": True, "models_evaluated": False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--tool-receipt", type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    base = args.base.resolve(strict=True)
    foundation.guard(base)
    if (os.getuid(), os.getgid()) != (1001, 1001):
        raise ValueError("The qualified image requires owner identity 1001:1001")
    prior = reuse.verified_prior(base, args.tool_receipt)
    reuse.verify_oracle(Path(__file__).resolve().parent)
    def stop(signum, frame): raise KeyboardInterrupt("Offline qualification interrupted")
    signal.signal(signal.SIGTERM, stop); signal.signal(signal.SIGINT, stop)
    with (base / "fbm-coder-19/worker.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        work = Path(tempfile.mkdtemp(prefix="aider-application.", dir=base / "coder-tools"))
        print("=== CODER-53: offline Aider application-receipt qualification ===", flush=True)
        print("Evidence:", work, flush=True)
        session = None
        result = {"stage": "aider-application-receipt-offline", "passed": False,
                  "models_evaluated": False, "worker_connected": False,
                  "automatic_coding_enabled": False, "image": reuse.IMAGE,
                  "prior_component": prior, "fixtures": []}
        try:
            reuse.verify_image(json.loads(isolation.docker("image", "inspect", reuse.IMAGE))[0])
            script = work / "aider_adapter.py"
            script.write_bytes(Path(adapter.__file__).read_bytes())
            result["adapter_sha256"] = sha(script.read_bytes())
            session = isolation.Session(base, work, owner="coder-aider-application-53")
            for kind in FIXTURES:
                directory = work / kind; directory.mkdir()
                root = directory / "source"; root.mkdir()
                for name, source in BASELINE.items(): (root / name).write_text(source)
                receipt = qualify_aider.run_adapter(session, reuse.IMAGE, root, directory / "state", script, kind, fixture=kind)
                host = verify_fixture(kind, receipt, root)
                result["fixtures"].append({"receipt": receipt, "host": host})
                print("PASS:", kind, "| completed:", receipt["completed"], "| no model call", flush=True)
            result["passed"] = len(result["fixtures"]) == 5
        except (Exception, KeyboardInterrupt) as error:
            result.update(passed=False, error=str(error)[:1000])
        finally:
            try:
                if session is not None: session.close()
                result["owned_containers_cleaned"] = True
                foundation.guard(base)
            except (Exception, KeyboardInterrupt) as error:
                result.update(passed=False, cleanup_or_guard_error=str(error)[:1000])
            result["files"] = {str(p.relative_to(work)): sha(p.read_bytes()) for p in work.rglob("*")
                               if p.is_file() and not p.is_symlink()}
            (work / "manifest.json").write_text(json.dumps(result, indent=2) + "\n")
        print("Manifest:", work / "manifest.json", flush=True)
        print("Coding remains paused. No model weights, application repositories or production services changed.", flush=True)
        if not result["passed"]: raise SystemExit("CODER-53 FAILED: inspect the offline component receipt")
        print("=== CODER-53 PASS: application receipts qualified offline; models remain unqualified ===", flush=True)


if __name__ == "__main__": main()
