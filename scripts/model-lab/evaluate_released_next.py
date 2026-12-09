"""CODER-71: correct context release; retain the exact CODER-70 wire configuration."""
import argparse
import difflib
import fcntl
import json
import os
from pathlib import Path
import signal
import tempfile
import time

import evaluate_structured_next as historical
from source_gate import file_bytes

previous = historical.previous
acquisition, compatibility = historical.acquisition, historical.compatibility
isolation, reuse, benchmark = historical.isolation, historical.reuse, historical.benchmark
contracts, checks, sha = historical.contracts, historical.checks, historical.sha
packet, sampling, generate = historical.packet, historical.sampling, historical.generate
bind_failed_attempt = historical.bind_failed_attempt
CONTEXT_PATH = "coder-tools/next-structured.4uo4uban/manifest.json"
CONTEXT_SHA = "a7e0a6aeff139d99b976f36bf7e64bc9780138c1ce008b39dd4f7cc891192511"


def bind_context_failure(base):
    raw = reuse.read_artifact(base, CONTEXT_PATH)
    if sha(raw) != CONTEXT_SHA:
        raise ValueError("Failed CODER-70 context-release receipt changed")
    value = json.loads(raw)
    required = {"stage": "coder-next-structured-70", "passed": False, "active_phase": "author",
        "models_evaluated": False, "author_generations_started": 1,
        "owned_containers_cleaned": True, "error_type": "ValueError"}
    if (any(type(value.get(k)) is not type(v) or value.get(k) != v for k, v in required.items())
            or any(value.get(k) for k in ("cleanup_error_type", "guard_error_type"))):
        raise ValueError("Expected the recorded pre-generation context-release failure")
    root = (base / CONTEXT_PATH).parent
    relative = "author-prompt/source/request.json"
    data = reuse.read_artifact(root, relative)
    if sha(data) != value.get("files", {}).get(relative) or data != json.dumps(packet()).encode():
        raise ValueError("Failed serialized packet differs from the retained configuration")
    for name in ("author/request.json", "author/response.json", "engine-isolation.json"):
        if name in value.get("files", {}) or (root / name).exists() or (root / name).is_symlink():
            raise ValueError("The failed attempt reached a later phase than recorded")
    try:
        file_bytes(root / "author-prompt/source", "request.json")
    except ValueError as error:
        if str(error) != "Approved source is not bounded text":
            raise ValueError("Context failure does not match the line-budget rejection") from None
    else:
        raise ValueError("Original packet no longer reproduces the source-reader failure")
    return {"path": str(base / CONTEXT_PATH), "sha256": CONTEXT_SHA,
        "packet_sha256": sha(data), "models_evaluated": False,
        "classification": "serialized-packet-line-limit-before-generation"}


def release_packet(controller, report):
    expected = packet()
    messages = expected["messages"]
    report["active_phase"] = "release-complete-message-text"
    sources = {f"message-{i}.txt": message["content"] for i, message in enumerate(messages)}
    # Scan original source text too, before its representation inside a JSON-valued prompt.
    sources.update({"original-" + name: text for name, text in previous.BASELINE.items()})
    gate = controller.gate("author-prompt", sources)
    released = {**expected, "messages": [{**m, "content":
        file_bytes(gate.cache, f"message-{i}.txt").decode()} for i, m in enumerate(messages)]}
    controller.session.guard()
    wire = json.dumps(released).encode()
    if wire != json.dumps(expected).encode():
        raise ValueError("Released messages differ from the unchanged CODER-70 packet")
    report["prompt_release"] = {"mode": "complete-message-text-before-serialization",
        "source_binding_sha256": gate.receipt["binding_sha256"],
        "message_sha256": {f"message-{i}.txt": sha(m["content"].encode()) for i, m in enumerate(messages)},
        "original_source_sha256": {name: sha(text.encode()) for name, text in previous.BASELINE.items()},
        "wire_sha256": sha(wire)}
    return wire


class StructuredBenchmark(historical.StructuredBenchmark):
    def __init__(self, base, work):
        super().__init__(base, work)
        self.session.owner = "coder-next-71"
        self.session.label = "bmc.owner=coder-next-71"
        self.session.prefix = "bmc-coder-next-71-" + work.name.rsplit('.', 1)[-1]


def ready_engine(controller, base, report):
    session = controller.session
    report["active_phase"] = "verify-existing-shards"
    directory = compatibility.verify_model(base, session.guard)
    report["available_ram_before_start"] = compatibility.memory_available()
    first = acquisition.artifacts()[0]["name"]
    engine = session.create("engine", isolation.ENGINE,
        ["--mount", f"type=bind,src={directory},dst=/models,readonly"],
        ["-m", "/models/" + first, "--alias", "Qwen-Coder-Tools", "--host", "127.0.0.1",
         "--port", "8080", "-t", "16", "-c", "8192", "-np", "1", "-b", "128",
         "-ub", "128", "--jinja"], memory=96 * 1024**3, cpus=None,
        mounts={"/models": (str(directory), False)})
    print("Emergency stop (isolated CODER-71 engine): docker stop -t 3", engine, flush=True)
    isolation.docker("start", engine)
    client = session.create("http", isolation.NODE, [], ["sleep", "2700"],
        network="container:" + engine, memory=192 * 1024**2, cpus=1, uid="65534:65534")
    isolation.docker("start", client)
    report["active_phase"] = "load-engine"
    deadline = time.monotonic() + 600
    while True:
        session.guard()
        if not json.loads(isolation.docker("inspect", engine))[0]["State"]["Running"]:
            raise ValueError("Owned structured-author engine exited")
        result = compatibility.request(session, client, "/health", "health")
        if result.get("status") == 200 and result.get("body") == {"status": "ok"}:
            print("Next ready: one publisher-sampled whole-file JSON completion", flush=True)
            return client
        if time.monotonic() >= deadline:
            raise TimeoutError("Structured-author readiness deadline exceeded")
        time.sleep(5)


def evaluate(base, work, prior, failed, compat):
    scripts = Path(benchmark.__file__).resolve().parent
    harness = work / "harness"
    harness.mkdir()
    for name in [p.name for p in scripts.glob('*.py')] + ["reservation-benchmark/worker.mjs"]:
        target = harness / name
        target.parent.mkdir(exist_ok=True)
        target.write_bytes((scripts / name).read_bytes())
    controller = None
    report = {"stage": "coder-next-released-71", "passed": False, "models_evaluated": False,
        "model_qualified": False, "worker_connected": False, "automatic_coding_enabled": False,
        "production_services_changed": False, "status": "blocked", "failed_trial_binding": failed,
        "compatibility": compat, "historical_comparison": prior,
        "model_revision": acquisition.REVISION, "quantization": "Q4_K_M",
        "sampler": sampling(), "author_mode": "whole-file-json-not-aider",
        "hypothesis": "Context release correction only; exact CODER-70 packet retained",
        "context_failure_binding": bind_context_failure(base)}
    try:
        controller = StructuredBenchmark(base, work)
        original_guard = controller.session.source_guard
        def guard():
            acquisition.guard(base, base / "models")
            original_guard()
        controller.session.source_guard = guard
        def verify(label, files, seed):
            return controller.verify(label, controller.gate(label, files), seed)
        def audit(label, files):
            return controller.audit(label, controller.gate(label, files))
        def author():
            released = release_packet(controller, report)
            client = ready_engine(controller, base, report)
            report["active_phase"] = "one-structured-completion"
            current, metadata = generate(controller.session, client, work / "author", released)
            benchmark.write_sources(work / "edits", current)
            patch = ''.join(''.join(difflib.unified_diff(previous.BASELINE[n].splitlines(True),
                current[n].splitlines(True), fromfile='a/'+n, tofile='b/'+n)) for n in sorted(current))
            (work / "candidate.patch").write_text(patch)
            return current, metadata
        previous.one_attempt(verify, audit, author, tuple(prior["sequences"]), report)
    except BaseException as error:
        report["error_type"] = type(error).__name__
    finally:
        try:
            raw = reuse.read_artifact(work, "author/response.json")
            tokens = json.loads(raw).get("usage", {}).get("completion_tokens")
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
            if bind_context_failure(base) != report["context_failure_binding"]:
                raise ValueError("Pre-generation failure evidence changed")
            if bind_failed_attempt(base) != failed or previous.bind_compatibility(base) != compat:
                raise ValueError("Prior trial evidence changed")
            compatibility.read_acquisition(base)
            reuse.verify_oracle(scripts)
            if reuse.verified_prior(base, base / previous.TOOL_PATH) != prior:
                raise ValueError("Historical comparison changed")
        except BaseException as error:
            report["guard_error_type"] = type(error).__name__
        report["passed"] = (report.get("task_checks_passed") is True and report["models_evaluated"] is True
            and report["owned_containers_cleaned"] is True
            and not any(k in report for k in ("error_type", "cleanup_error_type", "guard_error_type")))
        if not report["passed"]:
            report["status"] = "blocked"
        report["files"] = {str(p.relative_to(work)): sha(p.read_bytes())
                           for p in work.rglob('*') if p.is_file() and not p.is_symlink()}
        (work / "manifest.json").write_text(json.dumps(report, indent=2) + "\n")
        print("Manifest:", work / "manifest.json", flush=True)
        print("Known-task checks passed:", report.get("task_checks_passed", False), flush=True)
        print("Overall passed:", report["passed"], "| status:", report["status"], flush=True)
        print("Both pauses remain required; this known-task configuration cannot qualify broad coding.", flush=True)
    return report


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, required=True)
    base = parser.parse_args().base.absolute()
    acquisition.guard(base, base / "models")
    bind_context_failure(base)
    failed = bind_failed_attempt(base)
    compat = previous.bind_compatibility(base)
    compatibility.read_acquisition(base)
    compatibility.verify_images()
    reuse.verify_oracle(Path(benchmark.__file__).resolve().parent)
    prior = reuse.verified_prior(base, base / previous.TOOL_PATH)
    with os.fdopen(acquisition.private_open(base / "fbm-coder-19/worker.lock", os.O_RDWR | os.O_CREAT), "r+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with (base / "coder-tools/coder-71-once").open("x") as marker:
            work = Path(tempfile.mkdtemp(prefix="next-released.", dir=base / "coder-tools"))
            marker.write(str(work) + "\n")
        print("=== CODER-71: corrected context release; same structured/publisher configuration ===", flush=True)
        print("Evidence:", work, flush=True)
        if evaluate(base, work, prior, failed, compat).get("passed") is not True:
            raise SystemExit(1)

if __name__ == "__main__":
    def stopped(*_):
        raise InterruptedError("Corrected context-release trial interrupted")
    signal.signal(signal.SIGTERM, stopped)
    main()
