"""CODER-51: reuse attested Aider image; one predeclared Qwen sampler comparison."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import signal
import stat
import tempfile

import aider_adapter as adapter
import compare_aider_reservations as comparison
import install_foundation as foundation
import qualify_aider
import qualify_model_tools as isolation
from reservation_benchmark import BASELINE

TOOL_RECEIPT_SHA = "7366c2103cf42001ec368591c4146772df13c42bee2072095e3e3649f6bb5dbb"
IMAGE = "sha256:acbbed09f6f3273c9d9e264740e09b101125c4d70fa1ae01f6aebf9d64f2802e"
PROFILE = "qwen-publisher-v1"
# The original/public contract, reference and independent host oracle stay fixed.
ORACLE = {
    "reservation_benchmark.py": "3d6dead80ad76c68b15f49d9a6f9d7c6418237f13ee5ccb711b1bc0cfcde2219",
    "reservation_verifier.py": "fe45ab759c0c31d3f432aea5084ea6e181e1aff904755acfb82eaa7255b49e96",
    "reservation-benchmark/worker.mjs": "56f09b19f841524336061c7b498af139373ea71f063ca9be29655a933ca95534",
}


def sha(data): return hashlib.sha256(data).hexdigest()


def read_artifact(root, relative):
    path = root / relative
    if (not isinstance(relative, str) or Path(relative).is_absolute() or ".." in Path(relative).parts
            or root.is_symlink() or root.resolve(strict=True) != root
            or path.resolve(strict=True) != path):
        raise ValueError("Evidence path leaves its regular owned directory")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as source:
        info = os.fstat(source.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > 4 * 1024**2:
            raise ValueError("Evidence must be a bounded regular file")
        data = source.read(4 * 1024**2 + 1)
    if len(data) > 4 * 1024**2: raise ValueError("Oversized evidence")
    return data


def verified_prior(base, receipt_path):
    base = base.resolve(strict=True)
    work = receipt_path.parent
    if not work.is_relative_to(base / "coder-tools") or receipt_path.name != "tool-receipt.json":
        raise ValueError("Expected the existing coder-tools component receipt")
    raw = read_artifact(work, "tool-receipt.json")
    if sha(raw) != TOOL_RECEIPT_SHA:
        raise ValueError("Component receipt differs from the owner-supplied SHA-256")
    tool = json.loads(raw)
    if (tool.get("stage") != "aider-offline-edit-fixtures" or tool.get("passed") is not True
            or tool.get("tool_qualified") is not True or tool.get("models_evaluated") is not False
            or tool.get("image") != IMAGE or tool.get("worker_connected") is not False
            or tool.get("automatic_coding_enabled") is not False):
        raise ValueError("Component receipt is not the qualified offline Aider setup")
    fixtures = tool.get("offline_fixtures")
    if (not isinstance(fixtures, list) or len(fixtures) != 3
            or {f.get("fixture") for f in fixtures} != {"positive", "outside", "shell"}
            or any(f.get("fixture_passed") is not True or f.get("models_evaluated") is not False for f in fixtures)):
        raise ValueError("Three prior real-image fixtures were not established")
    outer = json.loads(read_artifact(work, "manifest.json"))
    files = outer.get("files", {})
    if (outer.get("passed") is not False or outer.get("tool_qualified") is not True
            or outer.get("models_evaluated") is not True or outer.get("owned_containers_cleaned") is not True
            or outer.get("image") != IMAGE or files.get("tool-receipt.json") != TOOL_RECEIPT_SHA):
        raise ValueError("Original failed comparison/cleanup evidence differs")
    # Bind the original sequences and two old sampler requests to their saved
    # outer artifact inventory; do not send old tests/results to the new model.
    matches = [name for name in files if name.startswith("comparison.") and name.endswith("/manifest.json")
               and len(Path(name).parts) == 2]
    if len(matches) != 1: raise ValueError("Expected exactly one retained comparison")
    name = matches[0]; raw = read_artifact(work, name)
    if sha(raw) != files[name]: raise ValueError("Original comparison manifest changed")
    old = json.loads(raw)
    if (old.get("passed") is not False or old.get("owned_containers_cleaned") is not True
            or old.get("model_sha256") != isolation.MODEL_SHA or old.get("engine") != isolation.ENGINE
            or old.get("adapter_image") != IMAGE or len(old.get("attempts", [])) != 2
            or old.get("max_candidate_generations") != 2 or old.get("max_feedback_repairs") != 1):
        raise ValueError("Original two-candidate Qwen comparison was not established")
    sequences = (old.get("development_seed"), old.get("unrevealed_seed"))
    if (any(type(n) is not int or not 0 <= n < 2**53 for n in sequences) or sequences[0] == sequences[1]):
        raise ValueError("Invalid retained sequence identities")
    directory = str(Path(name).parent)
    for index in (1, 2):
        name = directory + f"/aider-{index}/state/request.json"
        raw = read_artifact(work, name)
        if sha(raw) != files.get(name): raise ValueError("Original sampler request changed")
        request = json.loads(raw)
        if (request.get("temperature") != 0 or request.get("seed") != 1 or request.get("max_tokens") != 3072
                or request.get("model") != "Qwen-Coder-Tools"
                or any(k in request for k in ("top_p", "top_k", "min_p", "repeat_penalty"))):
            raise ValueError("Original request was not the recorded greedy baseline")
    return {"image": IMAGE, "tool_receipt_sha256": TOOL_RECEIPT_SHA,
            "original_comparison_sha256": files[matches[0]], "sequences": sequences,
            "prior_groups_passed": [sum(g["passed"] is True for g in a["development"]["groups"])
                                    for a in old["attempts"]]}


def verify_image(info):
    if (info.get("Id") != IMAGE or info.get("Config", {}).get("User") != "1001:1001"
            or info["Config"].get("Labels", {}).get("bmc.owner") != "coder-aider-50"):
        raise ValueError("Installed Aider image differs from the qualified immutable identity")


def verify_oracle(scripts):
    for name, expected in ORACLE.items():
        if sha(read_artifact(scripts, name)) != expected:
            raise ValueError("Frozen behavioral contract or oracle changed: " + name)


def main(*, reference=False):
    if type(reference) is not bool: raise ValueError("Invalid fixed reference selection")
    code = "CODER-52" if reference else "CODER-51"
    profile = "hermes-publisher-v1" if reference else PROFILE
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--tool-receipt", type=Path, required=True)
    parser.add_argument("--prior-receipt", type=Path, required=True)
    args = parser.parse_args()
    base = args.base.resolve(strict=True)
    foundation.guard(base)
    if (os.getuid(), os.getgid()) != (1001, 1001):
        raise ValueError("This qualified profile requires 1001:1001")
    scripts = Path(__file__).resolve().parent
    verify_oracle(scripts)
    prior = verified_prior(base, args.tool_receipt)
    def stop(signum, frame): raise KeyboardInterrupt("Comparison interrupted")
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    with (base / "fbm-coder-19/worker.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        work = Path(tempfile.mkdtemp(prefix="hermes-reference." if reference else "sampling-comparison.", dir=base / "coder-tools"))
        print("=== " + code + ": " + ("one-candidate Hermes reference" if reference else "fixed Qwen sampling comparison") + "; qualified image reused ===", flush=True)
        print("Evidence:", work, flush=True)
        result = {"stage": "hermes-one-candidate-reference" if reference else "qwen-publisher-sampling-development-comparison", "passed": False,
                  "sampling_profile": profile, "sampling_request": adapter.sampling_settings(profile),
                  "prior": prior, "frozen_oracle": ORACLE, "models_evaluated": False,
                  "worker_connected": False, "automatic_coding_enabled": False,
                  "scope": "Known development task; not unseen-task or repeated-run qualification"}
        session = None
        try:
            info = json.loads(isolation.docker("image", "inspect", IMAGE))[0]
            verify_image(info)
            (work / "image-identity.json").write_text(json.dumps({"Id": info["Id"], "User": info["Config"]["User"],
                "Owner": info["Config"]["Labels"]["bmc.owner"]}, indent=2))
            script = work / "aider_adapter.py"
            script.write_bytes(Path(adapter.__file__).read_bytes())
            # No rebuild/download: qualify the small adapter change using the
            # same three real-package offline cases in the existing image.
            session = isolation.Session(base, work, owner="coder-sampling-51")
            fixture_results = []
            for kind in ("positive", "outside", "shell"):
                directory = work / kind; directory.mkdir()
                root = directory / "source"; root.mkdir()
                for name, source in BASELINE.items(): (root / name).write_text(source)
                fixture_results.append(qualify_aider.run_adapter(session, IMAGE, root, directory / "state", script,
                                                               kind, fixture=kind))
                print("PASS: reused image, offline adapter", kind, flush=True)
            session.close(); session = None
            result["offline_fixtures"] = fixture_results
            foundation.guard(base)
            verify_oracle(scripts)
            result["comparison"] = comparison.evaluate(base, work, IMAGE, script, args.prior_receipt,
                sampling_profile=profile, sequences=prior["sequences"],
                model_profile="hermes-reference" if reference else "qwen")
            result["models_evaluated"] = result["comparison"].get("models_evaluated") is True
            result["passed"] = result["comparison"].get("passed") is True
        except (Exception, KeyboardInterrupt) as error:
            result.update(passed=False, error=str(error)[:1000])
        finally:
            try:
                if session is not None: session.close()
                result["owned_containers_cleaned"] = result.get("comparison", {}).get("owned_containers_cleaned", True)
                if result["owned_containers_cleaned"] is not True: raise ValueError("Model cleanup was not verified")
                foundation.guard(base)
                verify_oracle(scripts)
            except (Exception, KeyboardInterrupt) as error:
                result.update(passed=False, cleanup_or_guard_error=str(error)[:1000])
            result["files"] = {str(p.relative_to(work)): sha(p.read_bytes()) for p in work.rglob("*")
                               if p.is_file() and not p.is_symlink()}
            (work / "manifest.json").write_text(json.dumps(result, indent=2) + "\n")
        print("Manifest:", work / "manifest.json", flush=True)
        print("Coding remains paused. Previous failures remain recorded.", flush=True)
        if not result["passed"]: raise SystemExit(code + " FAILED: inspect component, sampler and model evidence separately")
        print("=== " + code + " PASS: one known-task comparison; broader coding remains unqualified ===", flush=True)


if __name__ == "__main__": main()
