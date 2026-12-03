"""Run CODER-49 while retaining CODER-48 as a failed blind baseline."""
import argparse
import difflib
import fcntl
import json
import os
from pathlib import Path
import secrets
import signal
import subprocess as sp
import tempfile

import install_foundation as foundation
import iterative_reservations as workflow
import qualify_model_tools as isolation
import qualify_reservation_benchmark as benchmark
import reservation_contracts as contracts
from reservation_benchmark import BASELINE, REFERENCE
from source_gate import sha


def model_request(session, client, work, label, kind, messages, tokens):
    directory = work / label; directory.mkdir()
    request = directory / "request.json"
    request.write_text(json.dumps({"model": "Qwen-Coder-Tools", "messages": messages, "temperature": 0,
        "seed": 1, "max_tokens": tokens, "stream": False, "cache_prompt": False,
        "response_format": workflow.response_format(kind)}))
    if request.stat().st_size > 48000:
        raise ValueError("Schema request exceeded its input budget")
    response = directory / "response.json"
    with request.open("rb") as inp, response.open("wb") as out, (directory / "http.log").open("wb") as err:
        session.guard()
        process = sp.Popen(["docker", "exec", "-i", client, "node", "-e", isolation.HTTP, "post"],
                           stdin=inp, stdout=out, stderr=err)
        try:
            session.wait(process, 620)
        finally:
            if process.poll() is None:
                process.kill(); process.wait(timeout=10)
    session.guard()
    if response.stat().st_size > 2 * 1024**2:
        raise ValueError("Oversized schema response")
    return json.loads(response.read_text())


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", required=True, type=Path)
    parser.add_argument("--prior-receipt", required=True, type=Path)
    options = parser.parse_args()
    base = options.base.resolve(strict=True); foundation.guard(base)
    prior = contracts.prior_receipt(base, options.prior_receipt)
    with (base / "fbm-coder-19/worker.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        work = Path(tempfile.mkdtemp(prefix="planned-reservations.", dir=base / "coder-tools"))
        print("=== CODER-49: schema-planned repair with at most one feedback retry ===", flush=True)
        print("Evidence:", work, flush=True)
        scripts = Path(__file__).resolve().parent
        harness = work / "harness"; harness.mkdir()
        for name in [p.name for p in scripts.glob("*.py")] + ["reservation-benchmark/worker.mjs"]:
            target = harness / name; target.parent.mkdir(exist_ok=True)
            target.write_bytes((scripts / name).read_bytes())
        development_seed = secrets.randbits(53)
        holdout_seed = development_seed
        while holdout_seed == development_seed: holdout_seed = secrets.randbits(53)
        result = {"stage": "schema-planned-reservation-repair", "passed": False, "prior_receipt": prior,
            "models_evaluated": False, "worker_connected": False, "automatic_coding_enabled": False,
            "development_seed": development_seed, "unrevealed_seed": holdout_seed,
            "max_candidate_generations": 2, "max_feedback_repairs": 1,
            "scope": "Assisted synthetic repair, distinct from the failed CODER-48 blind baseline",
            "review_independence": "Fresh messages using the same Qwen weights; no independent model",
            "engine": isolation.ENGINE, "model_sha256": isolation.MODEL_SHA, "runtime": isolation.NODE}
        controller = None
        try:
            controller = benchmark.Benchmark(base, work)
            gates = {}
            for label, files in (("baseline", BASELINE), ("reference", REFERENCE)):
                gates[label] = controller.gate(label, files)
                result[label] = controller.verify(label, gates[label], development_seed)
            defects = {group["name"] for group in result["baseline"].get("groups", []) if not group["passed"]}
            if (not {"keys", "invalid_quantities", "conservation", "duplicate_concurrency"} <= defects
                    or not workflow.host_passed(result["reference"])):
                raise ValueError("Unchanged original/reference controls were not established")
            # Verify the second sequence's oracle before any model call, too.
            gate = controller.gate("reference-unrevealed", REFERENCE)
            result["reference_unrevealed"] = controller.verify("reference-unrevealed", gate, holdout_seed)
            if not workflow.host_passed(result["reference_unrevealed"]):
                raise ValueError("Unrevealed sequence reference control failed")
            client = benchmark.ready_engine(controller, base)
            def request(label, kind, messages, tokens):
                print("Qwen:", label, "with enforced JSON schema", flush=True)
                result["models_evaluated"] = True
                return model_request(controller.session, client, work, "model-" + label, kind, messages, tokens)
            def verify(label, files, seed):
                gate = controller.gate(label, files)
                return controller.verify(label, gate, seed)
            files = {name: data.decode() for name, data in gates["baseline"].current().items()}
            final = workflow.workflow(request, verify, files, gates["baseline"].receipt,
                development_seed, holdout_seed, result, benchmark.review_messages)
            patch = "".join("".join(difflib.unified_diff(BASELINE[name].splitlines(True), final[name].splitlines(True),
                fromfile="a/" + name, tofile="b/" + name)) for name in sorted(contracts.NAMES))
            (work / "candidate.patch").write_text(patch)
        except Exception as error:
            result["passed"] = False; result["error"] = str(error)[:1000]
        finally:
            try:
                if controller is not None: controller.close()
                result["owned_containers_cleaned"] = True
                foundation.guard(base)
            except Exception as error:
                result["passed"] = False; result["cleanup_or_guard_error"] = str(error)[:1000]
            result["files"] = {str(p.relative_to(work)): sha(p.read_bytes()) for p in work.rglob("*")
                               if p.is_file() and not p.is_symlink()}
            (work / "manifest.json").write_text(json.dumps(result, indent=2) + "\n")
        print("Manifest:", work / "manifest.json", flush=True)
        print("Coding remains paused. CODER-48 retains its failed result; no application or production changes.", flush=True)
        if not result["passed"]:
            raise SystemExit("CODER-49 FAILED: planning, repair budget, test or review did not qualify")
        print("=== CODER-49 PASS: bounded assisted synthetic repair, unrevealed sequence and grounded review ===", flush=True)


if __name__ == "__main__":
    def stopped(signum, frame): raise InterruptedError("Owner stopped the assisted coding experiment")
    signal.signal(signal.SIGTERM, stopped)
    main()
