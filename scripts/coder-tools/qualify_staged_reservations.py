"""CODER-54: three fixed one-file Qwen stages, unchanged host oracle, no repairs."""
import argparse
import difflib
import fcntl
import json
import os
from pathlib import Path
import signal
import tempfile

import aider_adapter as adapter
import compare_aider_reservations as sampler
import install_foundation as foundation
import qualify_aider
import qualify_iterative_reservations as structured
import qualify_model_tools as isolation
import qualify_reservation_benchmark as benchmark
import qualify_sampling_comparison as reuse
import reservation_contracts as contracts
import staged_environment as environment
import staged_reservations as stages
from reservation_benchmark import BASELINE, REFERENCE
from source_gate import file_bytes, sha

PROFILE = "qwen-publisher-v1"


def evaluate(base, work, image, script, prior, navigation):
    print("Comparison evidence:", work, flush=True)
    scripts = Path(__file__).resolve().parent
    harness = work / "harness"; harness.mkdir()
    for name in [p.name for p in scripts.glob("*.py")] + ["reservation-benchmark/worker.mjs"]:
        target = harness / name; target.parent.mkdir(exist_ok=True)
        target.write_bytes((scripts / name).read_bytes())
    evidence = {"stage": "qwen-fixed-stages-development", "passed": False,
                "models_evaluated": False, "worker_connected": False, "automatic_coding_enabled": False,
                "model_sha256": isolation.MODEL_SHA, "engine": isolation.ENGINE, "runtime": isolation.NODE,
                "sampling_profile": PROFILE, "sampling_request": adapter.sampling_settings(PROFILE),
                "development_seed": prior["sequences"][0], "unrevealed_seed": prior["sequences"][1],
                "navigation_receipt": navigation,
                "review_independence": "Fresh messages using the same Qwen weights, not independent model judgment"}
    controller = None; final_files = None; announced = 0
    def checkpoint():
        nonlocal announced
        attempts = evidence.get("attempts", [])
        if len(attempts) > announced:
            item = attempts[-1]
            print("PHASE", item["phase"], "required checks:", "PASS" if item["phase_passed"] else "FAIL", flush=True)
            announced = len(attempts)
        (work / "progress.json").write_text(json.dumps(evidence, indent=2) + "\n")
    try:
        controller = benchmark.Benchmark(base, work)
        for label, files, seed in (("baseline", BASELINE, prior["sequences"][0]),
                                   ("reference", REFERENCE, prior["sequences"][0]),
                                   ("reference-unrevealed", REFERENCE, prior["sequences"][1])):
            gate = controller.gate(label, files)
            evidence[label] = controller.verify(label, gate, seed)
        defects = {g["name"] for g in evidence["baseline"].get("groups", []) if not g["passed"]}
        if (not {"keys", "invalid_quantities", "conservation", "duplicate_concurrency"} <= defects
                or not stages.checks.host_passed(evidence["reference"])
                or not stages.checks.host_passed(evidence["reference-unrevealed"])):
            raise ValueError("Original/reference controls were not established")
        root = work / "edits"; benchmark.write_sources(root, BASELINE)
        client = benchmark.ready_engine(controller, base)
        info = json.loads(isolation.docker("inspect", client))[0]
        network = info["HostConfig"]["NetworkMode"]
        if not network.startswith("container:") or network[len("container:"):] not in controller.session.owned:
            raise ValueError("Owned private inference namespace was not established")
        engine = network[len("container:"):]
        def author(phase, message, before):
            controller.session.guard()
            if any(file_bytes(root, name).decode() != text for name, text in before.items()):
                raise ValueError("Stage input differs from the accepted prior snapshot")
            controller.gate("input-" + phase["name"], before)
            directory = work / ("author-" + phase["name"]); directory.mkdir()
            path = directory / "message.txt"; path.write_text(message)
            print("Qwen stage:", phase["name"], "| writable:", phase["path"], "| one completion", flush=True)
            receipt = qualify_aider.run_adapter(controller.session, image, root, directory / "state", script,
                "author-" + phase["name"], message=path, engine=engine, sampling_profile=PROFILE,
                writable_file=phase["path"])
            effective = sampler.effective_sampling(controller.session, client, directory, adapter.sampling_settings(PROFILE))
            files = {name: file_bytes(root, name).decode() for name in sorted(BASELINE)}
            return files, {"receipt": receipt, "effective_sampling": effective,
                           "files": {name: sha(text.encode()) for name, text in files.items()}}
        def verify(label, files, seed):
            gate = controller.gate(label, files)
            return controller.verify(label, gate, seed)
        def review(files):
            print("Qwen: fresh schema-constrained review; no stage history or test feedback", flush=True)
            return structured.model_request(controller.session, client, work, "review", "review",
                                            benchmark.review_messages(files), 1024)
        final_files = stages.workflow(author, verify, review, BASELINE, *prior["sequences"], evidence, checkpoint)
    except (Exception, KeyboardInterrupt) as error:
        evidence.update(passed=False, error=str(error)[:1000])
    finally:
        try:
            if controller is not None: controller.close()
            evidence["owned_containers_cleaned"] = True
        except (Exception, KeyboardInterrupt) as error:
            evidence.update(passed=False, cleanup_error=str(error)[:1000])
        for path in [*work.glob("author-*/state/response.json"), work / "review/response.json"]:
            if path.is_file():
                try:
                    data = json.loads(path.read_text())
                    if type(data.get("usage", {}).get("completion_tokens")) is int and data["usage"]["completion_tokens"] > 0:
                        evidence["models_evaluated"] = True
                except (ValueError, TypeError): pass
        if final_files is not None:
            patch = "".join("".join(difflib.unified_diff(BASELINE[name].splitlines(True), final_files[name].splitlines(True),
                fromfile="a/" + name, tofile="b/" + name)) for name in sorted(BASELINE))
            (work / "returned-snapshot.patch").write_text(patch)
        evidence["patch_scope"] = "Workflow-returned snapshot" if final_files is not None else "No returned snapshot; inspect stage/source artifacts for the exception"
        evidence["files"] = {str(p.relative_to(work)): sha(p.read_bytes()) for p in work.rglob("*")
                             if p.is_file() and not p.is_symlink()}
        (work / "manifest.json").write_text(json.dumps(evidence, indent=2) + "\n")
    if evidence.get("error"): print("Comparison failure:", evidence["error"], flush=True)
    print("Comparison manifest:", work / "manifest.json", flush=True)
    return evidence


def main(*, qualified_scope=False):
    if type(qualified_scope) is not bool: raise ValueError("Invalid qualified-scope experiment mode")
    code = "CODER-56" if qualified_scope else "CODER-54"
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--tool-receipt", type=Path, required=True)
    parser.add_argument("--application-receipt", type=Path, required=True)
    parser.add_argument("--prior-receipt", type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077); base = args.base.resolve(strict=True); foundation.guard(base)
    if (os.getuid(), os.getgid()) != (1001, 1001): raise ValueError("Qualified profile requires 1001:1001")
    reuse.verify_oracle(Path(__file__).resolve().parent)
    prior = reuse.verified_prior(base, args.tool_receipt)
    component = environment.qualified_application(base, args.application_receipt)
    if qualified_scope and component.get("fixture_count") != 7:
        raise ValueError("CODER-56 requires the seven-case scoped receipt with verified kernel proof")
    navigation = contracts.prior_receipt(base, args.prior_receipt)
    def stop(signum, frame): raise KeyboardInterrupt("Staged experiment interrupted")
    signal.signal(signal.SIGTERM, stop); signal.signal(signal.SIGINT, stop)
    with (base / "fbm-coder-19/worker.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if qualified_scope:
            once = base / "coder-tools/coder-56-once"
            try: once.mkdir(mode=0o700)
            except FileExistsError:
                raise ValueError("CODER-56 already has a recorded attempt; inspect its evidence instead of relaunching") from None
        work = Path(tempfile.mkdtemp(prefix="qualified-stages." if qualified_scope else "staged-reservations.", dir=base / "coder-tools"))
        if qualified_scope:
            (once / "attempt.json").write_text(json.dumps({"experiment": code, "evidence": str(work),
                "component": component, "max_author_generations": 3, "max_review_generations": 1,
                "max_repairs": 0}, indent=2) + "\n")
        print("=== " + code + ": fixed three-stage Qwen development workflow ===", flush=True)
        print("Evidence:", work, flush=True)
        result = {"stage": "staged-reservation-qualification", "experiment": code, "passed": False,
                  "component": component, "original_comparison": prior,
                  "models_evaluated": False, "worker_connected": False, "automatic_coding_enabled": False,
                  "scope": "Known task with human-authored decomposition and changed total generation budget",
                  "max_author_generations": 3, "max_review_generations": 1, "max_repairs": 0,
                  "owned_containers_cleaned": False}
        try:
            reuse.verify_image(json.loads(isolation.docker("image", "inspect", reuse.IMAGE))[0])
            script = work / "aider_adapter.py"; script.write_bytes(Path(adapter.__file__).read_bytes())
            if qualified_scope:
                result["write_scope_probes"] = {"passed": True, "models_evaluated": False,
                    "reused_qualified_receipt": component,
                    "scope": "Seven offline cases and kernel proof verified from retained artifacts"}
                print("PASS: reused exact scoped adapter/image receipt and kernel proof; no setup repeated", flush=True)
            else:
                result["write_scope_probes"] = environment.scope_probes(base, work, reuse.IMAGE, script)
            result["owned_containers_cleaned"] = True
            directory = Path(tempfile.mkdtemp(prefix="comparison.", dir=work))
            result["comparison_directory"] = str(directory.relative_to(work))
            result["comparison"] = evaluate(base, directory, reuse.IMAGE, script, prior, navigation)
            result["models_evaluated"] = result["comparison"].get("models_evaluated") is True
            result["owned_containers_cleaned"] = result["comparison"].get("owned_containers_cleaned") is True
            result["passed"] = result["comparison"].get("passed") is True and result["owned_containers_cleaned"]
        except (Exception, KeyboardInterrupt) as error:
            result.update(passed=False, error=str(error)[:1000])
        finally:
            try:
                foundation.guard(base)
                reuse.verify_oracle(Path(__file__).resolve().parent)
            except (Exception, KeyboardInterrupt) as error: result.update(passed=False, guard_error=str(error)[:1000])
            result["files"] = {str(p.relative_to(work)): sha(p.read_bytes()) for p in work.rglob("*")
                               if p.is_file() and not p.is_symlink()}
            (work / "manifest.json").write_text(json.dumps(result, indent=2) + "\n")
        if result.get("error"): print("Failure:", result["error"], flush=True)
        print("Manifest:", work / "manifest.json", flush=True)
        print("Both coding pauses remain required; no model or image download/build, no worker enabled.", flush=True)
        if not result["passed"]: raise SystemExit(code + " FAILED: fixed stage budget ended; inspect saved evidence")
        print("=== " + code + " PASS: known-task staged workflow only; unseen-task acceptance still required ===", flush=True)


if __name__ == "__main__": main()
