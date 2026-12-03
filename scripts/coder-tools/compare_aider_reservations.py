"""Same local model/behavioral oracle; Aider owns edit prompts and application."""
import difflib
import json
import math
import subprocess as sp
from pathlib import Path
import secrets
import tempfile

import reference_runtime

import aider_adapter
import iterative_reservations as checks
import qualify_aider
import qualify_iterative_reservations as structured
import qualify_reservation_benchmark as benchmark
import reservation_contracts as contracts
from reservation_benchmark import BASELINE, CONTRACT, REFERENCE
from source_gate import file_bytes, sha


def verify_sampling_slots(data, expected):
    if not isinstance(data, list) or len(data) != 1 or not isinstance(data[0], dict):
        raise ValueError("Expected the single owned inference slot")
    slot = data[0]
    if slot.get("is_processing") is not False or not isinstance(slot.get("params"), dict):
        raise ValueError("Sampling parameters are unavailable after the owned completion")
    params = slot["params"]
    for key, value in expected.items():
        observed = params.get(key)
        if (type(observed) not in (int, float) or not math.isfinite(observed)
                or not math.isclose(observed, value, rel_tol=0, abs_tol=1e-5)):
            raise ValueError("Effective engine sampler differs at " + key)
    chain = params.get("samplers")
    if chain != ["penalties", "dry", "top_n_sigma", "top_k", "typ_p", "top_p", "min_p", "xtc", "temperature"]:
        raise ValueError("Effective engine sampling chain differs")
    if params.get("n_predict") != 3072:
        raise ValueError("Effective engine output budget differs")
    return {"slot": slot.get("id"), "effective": {k: params[k] for k in expected},
            "n_predict": params["n_predict"]}


def effective_sampling(session, client, directory, expected):
    session.guard()
    probe = sp.run(["docker", "exec", client, "node", "-e", benchmark.isolation.HTTP, "slots"],
                   capture_output=True, timeout=15, check=True)
    data = json.loads(probe.stdout)
    (directory / "sampling-slots.json").write_text(json.dumps(data, indent=2))
    result = verify_sampling_slots(data, expected)
    (directory / "effective-sampling.json").write_text(json.dumps({"response": data, "verified": result}, indent=2))
    session.guard()
    return result


def evaluate(base, parent, image, adapter_script, prior_path, *, sampling_profile="legacy", sequences=None, model_profile="qwen"):
    sampling = aider_adapter.sampling_settings(sampling_profile)
    alias, _ = aider_adapter.model_settings(model_profile)
    reference = model_profile == "hermes-reference"
    budget = 1 if reference else 2
    if sequences is not None and (not isinstance(sequences, tuple) or len(sequences) != 2
            or any(type(x) is not int or not 0 <= x < 2**53 for x in sequences) or sequences[0] == sequences[1]):
        raise ValueError("Invalid comparison sequence pair")
    prior = contracts.prior_receipt(base, prior_path)
    work = Path(tempfile.mkdtemp(prefix="comparison.", dir=parent))
    print("=== Actual " + alias + "/Aider comparison: " + sampling_profile + " ===", flush=True)
    print("Comparison evidence:", work, flush=True)
    scripts = Path(__file__).resolve().parent
    harness = work / "harness"; harness.mkdir()
    for name in [p.name for p in scripts.glob("*.py")] + ["reservation-benchmark/worker.mjs"]:
        target = harness / name; target.parent.mkdir(exist_ok=True)
        target.write_bytes((scripts / name).read_bytes())
    seed = secrets.randbits(53); holdout = seed
    while holdout == seed: holdout = secrets.randbits(53)
    if sequences is not None: seed, holdout = sequences
    result = {"sampling_profile": sampling_profile, "sampling_request": sampling,
        "author_model_profile": model_profile, "sequence_reuse": sequences is not None, "review_model_sha256": benchmark.isolation.MODEL_SHA, "review_sampling_profile": "legacy", "stage": "aider-hermes-reference-comparison" if reference else "aider-qwen-reservation-comparison", "passed": False, "prior_receipt": prior,
        "development_seed": seed, "unrevealed_seed": holdout, "adapter_image": image,
        "engine": benchmark.isolation.ENGINE, "model_sha256": reference_runtime.MODEL_SHA if reference else benchmark.isolation.MODEL_SHA,
        "runtime": benchmark.isolation.NODE,
        "max_candidate_generations": budget, "max_feedback_repairs": budget - 1, "attempts": [],
        "models_evaluated": False, "worker_connected": False, "automatic_coding_enabled": False,
        "review_independence": "Fresh Qwen messages reviewing Hermes code; tests remain the acceptance oracle" if reference else "Fresh messages using the same model, not an independent model"}
    controller = None
    try:
        controller = benchmark.Benchmark(base, work, timeout_seconds=9000 if reference else 2700)
        for label, files, selected in (("baseline", BASELINE, seed), ("reference", REFERENCE, seed),
                                       ("reference-unrevealed", REFERENCE, holdout)):
            gate = controller.gate(label, files)
            result[label] = controller.verify(label, gate, selected)
        defects = {g["name"] for g in result["baseline"].get("groups", []) if not g["passed"]}
        if (not {"keys", "invalid_quantities", "conservation", "duplicate_concurrency"} <= defects
                or not checks.host_passed(result["reference"]) or not checks.host_passed(result["reference-unrevealed"])):
            raise ValueError("Original development/unrevealed controls were not established")
        root = work / "edits"; benchmark.write_sources(root, BASELINE)
        client = reference_runtime.ready_engine(controller, base) if reference else benchmark.ready_engine(controller, base)
        # ready_engine creates engine immediately before its HTTP client. Resolve
        # the engine through that client's inspected namespace, not a name search.
        info = json.loads(benchmark.isolation.docker("inspect", client))[0]
        network = info["HostConfig"]["NetworkMode"]
        if not network.startswith("container:"): raise ValueError("Private engine namespace was not established")
        engine = network[len("container:"):]
        if engine not in controller.session.owned: raise ValueError("Aider engine is not owned by this attempt")
        previous = BASELINE; development = None; feedback = None
        for number in range(1, budget + 1):
            directory = work / ("aider-" + str(number)); directory.mkdir()
            message = directory / "message.txt"
            text = (CONTRACT.split("Change only keys.mjs", 1)[0]
                + "\nEdit only keys.mjs, inventory.mjs and reservations.mjs using Aider SEARCH/REPLACE blocks. "
                "Use built-in JavaScript primitives and relative imports among these files. "
                "No process/global access, eval, dynamic loading, dependencies, I/O, tests or shell commands. "
                "Review every public contract requirement before editing.")
            if feedback is not None: text += "\nTrusted development feedback:\n" + json.dumps(feedback)
            message.write_text(text)
            print("Aider/" + alias + " candidate", number, "with at most one local completion", flush=True)
            receipt = qualify_aider.run_adapter(controller.session, image, root, directory / "state", adapter_script,
                "aider-" + str(number), message=message, engine=engine, sampling_profile=sampling_profile, model_profile=model_profile)
            effective = None
            if sampling_profile != "legacy":
                effective = effective_sampling(controller.session, client, directory, sampling)
            content = {name: file_bytes(root, name).decode() for name in sorted(aider_adapter.NAMES)}
            current = contracts.candidate({"choices": [{"finish_reason": "stop", "message": {
                "role": "assistant", "content": json.dumps({"files": content})}}]})
            if current == previous: raise ValueError("Aider returned unchanged source; no further retries")
            gate = controller.gate("candidate-" + str(number), current)
            development = controller.verify("candidate-" + str(number), gate, seed)
            result["attempts"].append({"number": number, "adapter_receipt": receipt, "effective_sampling": effective, "development": development,
                "files": {name: sha(text.encode()) for name, text in current.items()}})
            previous = current
            if checks.host_passed(development): break
            if number == 1: feedback = checks.feedback(development)
        if checks.host_passed(development):
            gate = controller.gate("unrevealed", previous)
            result["unrevealed_sequence"] = controller.verify("unrevealed", gate, holdout)
        else:
            result["stop_reason"] = "One-candidate Hermes reference budget exhausted" if reference else "Two-candidate Aider development budget exhausted"
        if reference:
            reference_runtime.stop_author(controller.session, client)
            result["author_stopped_before_review"] = True
            client = benchmark.ready_engine(controller, base)
        print("Qwen: fresh schema-constrained review of Aider candidate", flush=True)
        reviewed = structured.model_request(controller.session, client, work, "review", "review",
                                            benchmark.review_messages(previous), 1024)
        result["review"] = contracts.review(reviewed, previous)
        result["passed"] = (checks.host_passed(development) and checks.host_passed(result.get("unrevealed_sequence", {}))
                            and result["review"]["disposition"] == "approve")
        patch = "".join("".join(difflib.unified_diff(BASELINE[name].splitlines(True), previous[name].splitlines(True),
            fromfile="a/" + name, tofile="b/" + name)) for name in sorted(aider_adapter.NAMES))
        (work / "candidate.patch").write_text(patch)
    except (Exception, KeyboardInterrupt) as error:
        result["passed"] = False; result["error"] = str(error)[:1000]
    finally:
        try:
            if controller is not None: controller.close()
            result["owned_containers_cleaned"] = True
        except Exception as error:
            result["passed"] = False; result["cleanup_error"] = str(error)[:1000]
        response_paths = [*work.glob("aider-*/state/response.json"), work / "review/response.json"]
        for path in response_paths:
            if path.is_file():
                try:
                    data = json.loads(path.read_text())
                    if (data.get("choices") and type(data.get("usage", {}).get("completion_tokens")) is int
                            and data["usage"]["completion_tokens"] > 0):
                        result["models_evaluated"] = True
                except (ValueError, TypeError): pass
        result["files"] = {str(p.relative_to(work)): sha(p.read_bytes()) for p in work.rglob("*")
                           if p.is_file() and not p.is_symlink()}
        (work / "manifest.json").write_text(json.dumps(result, indent=2) + "\n")
    print("Comparison manifest:", work / "manifest.json", flush=True)
    return result
