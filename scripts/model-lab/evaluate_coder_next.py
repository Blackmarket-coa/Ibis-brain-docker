"""CODER-69: one Next/Aider attempt on the known difficult reservation contract."""
import argparse
import difflib
import fcntl
import json
import os
from pathlib import Path
import signal
import tempfile
import time

import qualify_coder_next as compatibility
import acquire_coder_next as acquisition

import aider_adapter
import compare_aider_reservations as sampler
import iterative_reservations as checks
import qualify_aider
import qualify_identity_audit as identity
import qualify_model_tools as isolation
import qualify_reservation_benchmark as benchmark
import qualify_sampling_comparison as reuse
import reservation_contracts as contracts
import staged_environment as application
from reservation_benchmark import BASELINE, REFERENCE, CONTRACT
from source_gate import file_bytes, sha

COMPAT_PATH = "coder-tools/model-compatibility.n6v8auzo/manifest.json"
COMPAT_SHA = "64f52cd327390bf325eca8cc5386377820f69465842c13ff5514ffb523840158"
TOOL_PATH = "coder-tools/aider-adapter.6b8dgez6/tool-receipt.json"
APPLICATION_PATH = "coder-tools/aider-scoped-application.j_8yo95e/manifest.json"
IDENTITY_GROUPS = {"escape_aliases", "boundaries_and_unicode", "meaningful_input_distinctions",
                   "generated_compositions", "invalid_arguments"}


def bind_compatibility(base):
    raw = reuse.read_artifact(base, COMPAT_PATH)
    if sha(raw) != COMPAT_SHA:
        raise ValueError("CODER-68 receipt differs from owner-supplied hash")
    value = json.loads(raw)
    expected = {"stage": "coder-next-compatibility-68", "passed": True,
        "compatibility_smoke_passed": True, "engine_ready": True, "models_evaluated": True,
        "model_qualified": False, "chat_smoke_requests": 1, "owned_containers_cleaned": True,
        "automatic_coding_enabled": False, "production_services_changed": False,
        "acquisition_sha256": compatibility.ACQUISITION_SHA}
    if (any(type(value.get(k)) is not type(v) or value.get(k) != v for k, v in expected.items())
            or any(value.get(k) for k in ("error_type", "cleanup_error_type", "guard_error_type"))):
        raise ValueError("Expected completed, cleaned CODER-68 compatibility only")
    return {"path": str(base / COMPAT_PATH), "sha256": COMPAT_SHA}


def audit_passed(value):
    expanded = value.get("expanded", {})
    groups = expanded.get("groups", [])
    valid = (type(value.get("runtime_exit")) is int and value["runtime_exit"] == 0
        and not value.get("runtime_error")
        and value.get("historical_fixed_cases", {}).get("passed") is True
        and type(expanded.get("assertions")) is int and expanded["assertions"] > 0
        and type(expanded.get("operations")) is int and expanded["operations"] > 0
        and isinstance(groups, list) and len(groups) == 5
        and {g.get("name") for g in groups} == IDENTITY_GROUPS
        and all(type(g.get("passed")) is bool for g in groups)
        and type(expanded.get("passed")) is bool
        and expanded["passed"] == all(g["passed"] for g in groups))
    if not valid:
        raise ValueError("Incomplete expanded identity audit")
    return expanded["passed"]


def one_attempt(verify, audit, author, seeds, report):
    if (not isinstance(seeds, tuple) or len(seeds) != 2 or seeds[0] == seeds[1]
            or any(type(n) is not int or not 0 <= n < 2**53 for n in seeds)):
        raise ValueError("Expected the two bound historical sequence identities")
    dev, held = seeds
    report.update(max_candidate_generations=1, author_generations_started=0,
                  max_feedback_repairs=0, max_review_generations=0, task_checks_passed=False,
                  known_disclosed_development_task=True, unseen_task_qualified=False,
                  status="blocked", sequence_reuse=True)
    controls = report["controls"] = {}
    for label, files, seed in (("baseline", BASELINE, dev), ("reference", REFERENCE, dev),
                               ("reference-held", REFERENCE, held)):
        report["active_phase"] = label
        controls[label] = verify(label, files, seed)
    defects = {g["name"] for g in controls["baseline"].get("groups", []) if g.get("passed") is False}
    if (not {"keys", "invalid_quantities", "conservation", "duplicate_concurrency"} <= defects
            or not checks.host_passed(controls["reference"])
            or not checks.host_passed(controls["reference-held"])):
        raise ValueError("Frozen baseline/reference controls failed; no model generation")
    report["active_phase"] = "reference-expanded"
    controls["reference-expanded"] = audit("reference-expanded", REFERENCE)
    mutant = {**REFERENCE, "keys.mjs": REFERENCE["keys.mjs"].replace(
        "return JSON.stringify([owner, requestId]);",
        "return owner.replace(/:/g, '%3A') + ':' + requestId.replace(/:/g, '%3A');")}
    report["active_phase"] = "alias-mutation"
    controls["alias-mutation"] = audit("alias-mutation", mutant)
    if not audit_passed(controls["reference-expanded"]) or audit_passed(controls["alias-mutation"]):
        raise ValueError("Expanded identity controls failed; no model generation")
    report["author_generations_started"] = 1
    report["active_phase"] = "author"
    files, metadata = author()
    current = contracts.candidate({"choices": [{"finish_reason": "stop", "message": {
        "role": "assistant", "content": json.dumps({"files": files})}}]})
    report["author"] = metadata
    if current == BASELINE:
        raise ValueError("Unchanged candidate; no repair or retry")
    report["active_phase"] = "candidate-development"
    report["development"] = verify("candidate", current, dev)
    if not checks.host_passed(report["development"]):
        report["stop_reason"] = "Development checks failed; one-candidate budget ended"
        return current
    report["active_phase"] = "candidate-held-sequence"
    report["held_sequence"] = verify("candidate-held", current, held)
    if not checks.host_passed(report["held_sequence"]):
        report["stop_reason"] = "Separate sequence checks failed; no repair or retry"
        return current
    report["active_phase"] = "candidate-expanded-identity"
    report["expanded_identity"] = audit("candidate-expanded", current)
    if not audit_passed(report["expanded_identity"]):
        report["stop_reason"] = "Expanded identity checks failed; no repair or retry"
        return current
    report.update(task_checks_passed=True, status="awaiting_review",
                  stop_reason="Known-task checks passed; maintainer review and unseen tasks remain")
    return current


class NextBenchmark(identity.AuditBenchmark):
    def __init__(self, base, work):
        super().__init__(base, work)
        if self.session.owned:
            raise ValueError("Cannot relabel an existing owned container")
        self.session.owner = "coder-next-69"
        self.session.label = "bmc.owner=coder-next-69"
        self.session.prefix = "bmc-coder-next-69-" + work.name.rsplit('.', 1)[-1]


def ready_engine(controller, base, report):
    session = controller.session
    compatibility.read_acquisition(base)
    compatibility.verify_images()
    report["active_phase"] = "verify-next-shards"
    directory = compatibility.verify_model(base, session.guard)
    report["available_ram_before_start"] = compatibility.memory_available()
    first = acquisition.artifacts()[0]["name"]
    report["active_phase"] = "load-next-engine"
    engine = session.create("engine", isolation.ENGINE,
        ["--mount", f"type=bind,src={directory},dst=/models,readonly"],
        ["-m", "/models/" + first, "--alias", "Qwen-Coder-Tools", "--host", "127.0.0.1",
         "--port", "8080", "-t", "16", "-c", "8192", "-np", "1", "-b", "128",
         "-ub", "128", "--jinja"], memory=96 * 1024**3, cpus=None,
        mounts={"/models": (str(directory), False)})
    print("Emergency stop (isolated CODER-69 engine): docker stop -t 3", engine, flush=True)
    isolation.docker("start", engine)
    client = session.create("http", isolation.NODE, [], ["sleep", "2700"],
        network="container:" + engine, memory=192 * 1024**2, cpus=1, uid="65534:65534")
    isolation.docker("start", client)
    deadline = time.monotonic() + 600
    while True:
        session.guard()
        if not json.loads(isolation.docker("inspect", engine))[0]["State"]["Running"]:
            raise ValueError("Owned Next engine exited; inspect saved logs")
        response = compatibility.request(session, client, "/health", "health")
        if response.get("status") == 200 and response.get("body") == {"status": "ok"}:
            print("Next engine ready: one 3072-token Aider completion; no review or repair", flush=True)
            return engine, client
        if time.monotonic() >= deadline:
            raise TimeoutError("Next readiness exceeded 600 seconds")
        time.sleep(5)


def evaluate(base, work, prior, app, compatibility_receipt):
    scripts = Path(benchmark.__file__).resolve().parent
    harness = work / "harness"
    harness.mkdir()
    for name in [p.name for p in scripts.glob('*.py')] + ["reservation-benchmark/worker.mjs"]:
        target = harness / name
        target.parent.mkdir(exist_ok=True)
        target.write_bytes((scripts / name).read_bytes())
    controller = None
    report = {"stage": "coder-next-reservations-69", "passed": False,
              "models_evaluated": False, "model_qualified": False,
              "worker_connected": False, "automatic_coding_enabled": False,
              "production_services_changed": False, "compatibility": compatibility_receipt,
              "adapter_component": app, "historical_comparison": prior,
              "model_revision": acquisition.REVISION, "quantization": "Q4_K_M",
              "model_artifacts": [{k: s[k] for k in ("name", "size", "sha256")}
                                  for s in acquisition.artifacts()],
              "sampling_profile": "legacy", "sampling_request": aider_adapter.sampling_settings("legacy"),
              "context": 8192, "output_tokens": 3072, "status": "blocked"}
    try:
        controller = NextBenchmark(base, work)
        original_guard = controller.session.source_guard
        def source_guard():
            acquisition.guard(base, base / "models")
            original_guard()
        controller.session.source_guard = source_guard
        def verify(label, files, seed):
            return controller.verify(label, controller.gate(label, files), seed)
        def audit(label, files):
            return controller.audit(label, controller.gate(label, files))
        def author():
            root = work / "edits"
            benchmark.write_sources(root, BASELINE)
            controller.gate("author-input", BASELINE)
            text = (CONTRACT.split("Change only keys.mjs", 1)[0]
                + "\nEdit only keys.mjs, inventory.mjs and reservations.mjs using Aider SEARCH/REPLACE blocks. "
                "Use built-in JavaScript primitives and relative imports among these files. "
                "No process/global access, eval, dynamic loading, dependencies, I/O, tests or shell commands. "
                "Review every public contract requirement before editing.")
            gate = controller.gate("author-prompt", {"prompt.txt": text})
            message = work / "message.txt"
            message.write_bytes(file_bytes(gate.cache, "prompt.txt"))
            script = work / "aider_adapter.py"
            script.write_bytes(Path(aider_adapter.__file__).read_bytes())
            engine, client = ready_engine(controller, base, report)
            directory = work / "author"
            directory.mkdir()
            report["active_phase"] = "one-aider-completion"
            receipt = qualify_aider.run_adapter(controller.session, reuse.IMAGE, root,
                directory / "state", script, "author", message=message, engine=engine,
                sampling_profile="legacy", model_profile="qwen")
            effective = sampler.effective_sampling(controller.session, client, directory,
                                                   aider_adapter.sampling_settings("legacy"))
            if receipt.get("completed") is not True:
                raise ValueError("Aider did not apply a complete in-scope edit")
            files = {n: file_bytes(root, n).decode() for n in sorted(BASELINE)}
            patch = ''.join(''.join(difflib.unified_diff(BASELINE[n].splitlines(True), files[n].splitlines(True),
                fromfile='a/'+n, tofile='b/'+n)) for n in sorted(BASELINE))
            (work / "candidate.patch").write_text(patch)
            return files, {"receipt": receipt, "effective_sampling": effective,
                           "source_sha256": {n: sha(t.encode()) for n, t in files.items()}}
        one_attempt(verify, audit, author, tuple(prior["sequences"]), report)
    except BaseException as error:
        report["error_type"] = type(error).__name__
    finally:
        response = work / "author/state/response.json"
        if response.is_file():
            try:
                tokens = json.loads(response.read_text()).get("usage", {}).get("completion_tokens")
                report["models_evaluated"] = type(tokens) is int and tokens > 0
            except Exception:
                pass
        try:
            if controller is not None:
                controller.close()
            report["owned_containers_cleaned"] = True
        except BaseException as error:
            report["owned_containers_cleaned"] = False
            report["cleanup_error_type"] = type(error).__name__
        try:
            acquisition.guard(base, base / "models")
            bind_compatibility(base)
            compatibility.read_acquisition(base)
            reuse.verify_oracle(scripts)
            if application.qualified_application(base, base / APPLICATION_PATH) != app:
                raise ValueError("Qualified application evidence changed")
            if reuse.verified_prior(base, base / TOOL_PATH) != prior:
                raise ValueError("Historical comparison evidence changed")
        except BaseException as error:
            report["guard_error_type"] = type(error).__name__
        report["passed"] = (report.get("task_checks_passed") is True
            and report["models_evaluated"] is True and report["owned_containers_cleaned"] is True
            and not any(k in report for k in ("error_type", "cleanup_error_type", "guard_error_type")))
        if not report["passed"]:
            report["status"] = "blocked"
        report["files"] = {str(p.relative_to(work)): sha(p.read_bytes())
                           for p in work.rglob('*') if p.is_file() and not p.is_symlink()}
        (work / "manifest.json").write_text(json.dumps(report, indent=2) + "\n")
        print("Manifest:", work / "manifest.json", flush=True)
        print("Known-task checks passed:", report.get("task_checks_passed", False), flush=True)
        print("Overall passed:", report["passed"], "| status:", report["status"], flush=True)
        print("Both coding pauses remain required; model remains unqualified for broad use.", flush=True)
    return report


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, required=True)
    base = parser.parse_args().base.absolute()
    acquisition.guard(base, base / "models")
    compatibility_receipt = bind_compatibility(base)
    compatibility.read_acquisition(base)
    compatibility.verify_images()
    reuse.verify_oracle(Path(benchmark.__file__).resolve().parent)
    prior = reuse.verified_prior(base, base / TOOL_PATH)
    app = application.qualified_application(base, base / APPLICATION_PATH)
    reuse.verify_image(json.loads(isolation.docker("image", "inspect", reuse.IMAGE))[0])
    with os.fdopen(acquisition.private_open(base / "fbm-coder-19/worker.lock", os.O_RDWR | os.O_CREAT), "r+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with (base / "coder-tools/coder-69-once").open("x") as marker:
            work = Path(tempfile.mkdtemp(prefix="next-reservations.", dir=base / "coder-tools"))
            marker.write(str(work) + "\n")
        print("=== CODER-69: one Next/Aider known-task development attempt ===", flush=True)
        print("Evidence:", work, flush=True)
        report = evaluate(base, work, prior, app, compatibility_receipt)
        if report.get("passed") is not True:
            raise SystemExit(1)


if __name__ == "__main__":
    def stopped(*_):
        raise InterruptedError("Known-task trial interrupted")
    signal.signal(signal.SIGTERM, stopped)
    main()
