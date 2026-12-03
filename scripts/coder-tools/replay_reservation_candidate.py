"""Diagnose one saved fenced answer; never turn a failed strict run into a pass."""
import argparse
import copy
import difflib
import fcntl
import json
import os
from pathlib import Path, PurePosixPath
import re
import signal
import tempfile

import install_foundation as foundation
import qualify_reservation_benchmark as benchmark
import reservation_contracts as contracts
from reservation_benchmark import BASELINE, REFERENCE
from source_gate import sha


def decode_fenced_response(response):
    # Keep the normal author/reviewer parser strict. Only this diagnostic can
    # remove one whole-response json fence, without changing any source bytes.
    try:
        contracts.answer(response)
    except json.JSONDecodeError:
        pass
    else:
        raise ValueError("Diagnostic expects an answer rejected by the strict JSON parser")
    text = response["choices"][0]["message"]["content"]
    match = re.fullmatch(r"```json\r?\n(.*)\r?\n```", text.strip(), re.DOTALL)
    if match is None or "```" in match[1]:
        raise ValueError("Expected exactly one complete json fence without prose or nested fences")
    normalized = copy.deepcopy(response)
    normalized["choices"][0]["message"]["content"] = match[1]
    files = contracts.candidate(normalized)
    return files, {"removed_outer_json_fence": True, "source_text_modified": False,
                   "raw_content_sha256": sha(text.encode()), "json_body_sha256": sha(match[1].encode())}


def load_attempt(base, attempt):
    path = Path(attempt)
    if path.is_symlink():
        raise ValueError("Attempt path cannot be a symlink")
    path = path.resolve(strict=True)
    if path.parent != (base / "coder-tools").resolve() or not path.name.startswith("reservation-benchmark."):
        raise ValueError("Expected one owned synthetic reservation attempt")
    manifest_path = path / "manifest.json"
    if manifest_path.is_symlink() or manifest_path.stat().st_size > 2 * 1024**2:
        raise ValueError("Invalid original manifest")
    raw_manifest = manifest_path.read_bytes()
    manifest = json.loads(raw_manifest, object_pairs_hook=contracts.unique)
    if (manifest.get("stage") != "synthetic-reservation-code-edit" or manifest.get("passed") is not False
            or manifest.get("models_evaluated") is not True or manifest.get("worker_connected") is not False
            or manifest.get("automatic_coding_enabled") is not False
            or manifest.get("owned_containers_cleaned") is not True
            or not str(manifest.get("error", "")).startswith("Expecting value:")
            or "candidate" in manifest or "review" in manifest):
        raise ValueError("Expected the failed strict-JSON author stage, before candidate tests/review")
    files = manifest.get("files")
    if not isinstance(files, dict) or not 1 <= len(files) <= 1000:
        raise ValueError("Original run has no bounded artifact manifest")
    for name, expected in files.items():
        relative = PurePosixPath(name)
        if (relative.is_absolute() or str(relative) != name or ".." in relative.parts
                or not re.fullmatch(r"[a-f0-9]{64}", expected)):
            raise ValueError("Invalid original artifact binding")
        item = path / name
        if (item.is_symlink() or item.resolve(strict=True) != item or not item.is_file()
                or item.stat().st_size > 64 * 1024**2 or sha(item.read_bytes()) != expected):
            raise ValueError("Original artifact changed: " + name)
    scripts = Path(__file__).resolve().parent
    # Use exactly the original behavioral contract, oracle, adapter and runtime
    # controller. The new diagnostic does not relax or rewrite those checks.
    for name in ("reservation_benchmark.py", "reservation_verifier.py", "reservation_contracts.py",
                 "qualify_reservation_benchmark.py", "reservation-benchmark/worker.mjs"):
        if files.get("harness/" + name) != sha((scripts / name).read_bytes()):
            raise ValueError("Replay harness differs from the original: " + name)
    for name, source in BASELINE.items():
        if files.get("baseline/source/" + name) != sha(source.encode()):
            raise ValueError("Original source differs from the replay fixture")
    seed = manifest.get("verification_seed")
    if type(seed) is not int or not 0 <= seed < 2**53:
        raise ValueError("Original verifier seed is missing")
    response_path = path / "author/response.json"
    if files.get("author/response.json") != sha(response_path.read_bytes()):
        raise ValueError("Original response lacks its exact evidence binding")
    response = json.loads(response_path.read_bytes(), object_pairs_hook=contracts.unique)
    candidate, normalization = decode_fenced_response(response)
    return path, seed, candidate, {"manifest": str(manifest_path), "manifest_sha256": sha(raw_manifest),
        "response_sha256": files["author/response.json"], "normalization": normalization}


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", required=True, type=Path)
    parser.add_argument("--attempt", required=True, type=Path)
    options = parser.parse_args()
    base = options.base.resolve(strict=True); foundation.guard(base)
    with (base / "fbm-coder-19/worker.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        original, seed, candidate, evidence = load_attempt(base, options.attempt)
        work = Path(tempfile.mkdtemp(prefix="reservation-diagnostic.", dir=base / "coder-tools"))
        print("=== CODER-48: saved-answer diagnostic; no new model generation ===", flush=True)
        print("Evidence:", work, flush=True)
        scripts = Path(__file__).resolve().parent
        harness = work / "harness"; harness.mkdir()
        for name in [p.name for p in scripts.glob("*.py")] + ["reservation-benchmark/worker.mjs"]:
            target = harness / name; target.parent.mkdir(exist_ok=True)
            target.write_bytes((scripts / name).read_bytes())
        result = {"stage": "saved-reservation-candidate-diagnostic", "original": evidence,
            "verification_seed": seed, "diagnostic_completed": False, "original_benchmark_passed": False,
            "models_evaluated": False, "new_model_generation": False, "fresh_review_performed": False,
            "worker_connected": False, "automatic_coding_enabled": False}
        controller = None
        try:
            controller = benchmark.Benchmark(base, work)
            original_check = controller.check
            def check():
                original_check()
                if (sha((original / "manifest.json").read_bytes()) != evidence["manifest_sha256"]
                        or sha((original / "author/response.json").read_bytes()) != evidence["response_sha256"]):
                    raise ValueError("Original saved evidence changed during diagnosis")
            controller.session.source_guard = check
            for label, sources in (("baseline", BASELINE), ("reference", REFERENCE)):
                gate = controller.gate(label, sources)
                result[label] = controller.verify(label, gate, seed)
            defects = {g["name"] for g in result["baseline"].get("groups", []) if not g["passed"]}
            if (not {"keys", "invalid_quantities", "conservation", "duplicate_concurrency"} <= defects
                    or result["reference"].get("passed") is not True):
                raise ValueError("The original control criteria were not reproduced")
            gate = controller.gate("candidate", candidate)
            result["candidate_scan"] = gate.receipt
            result["candidate"] = controller.verify("candidate", gate, seed)
            diff = "".join("".join(difflib.unified_diff(BASELINE[name].splitlines(True), candidate[name].splitlines(True),
                fromfile="a/" + name, tofile="b/" + name)) for name in sorted(contracts.NAMES))
            (work / "candidate.patch").write_text(diff)
            result["diagnostic_completed"] = True
        except Exception as error:
            result["error"] = str(error)[:1000]
        finally:
            try:
                if controller is not None: controller.close()
                result["owned_containers_cleaned"] = True
                foundation.guard(base)
            except Exception as error:
                result["diagnostic_completed"] = False; result["cleanup_or_guard_error"] = str(error)[:1000]
            result["files"] = {str(p.relative_to(work)): sha(p.read_bytes()) for p in work.rglob("*")
                               if p.is_file() and not p.is_symlink()}
            (work / "manifest.json").write_text(json.dumps(result, indent=2) + "\n")
        print("Manifest:", work / "manifest.json", flush=True)
        for group in result.get("candidate", {}).get("groups", []):
            print("candidate", group["name"], "PASS" if group["passed"] else "FAIL: " + group["error"], flush=True)
        if not result["diagnostic_completed"]:
            raise SystemExit("DIAGNOSTIC FAILED: inspect the retained error; original CODER-48 remains failed")
        print("DIAGNOSTIC COMPLETE: original CODER-48 remains failed; no new generation or review", flush=True)
        print("Coding remains paused. Original evidence and application/production services were not changed.", flush=True)


if __name__ == "__main__":
    def stopped(signum, frame):
        raise InterruptedError("Owner stopped the saved-answer diagnostic")
    signal.signal(signal.SIGTERM, stopped)
    main()
