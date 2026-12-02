"""Install a single owner CI review service after verifying its ledger and launcher."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile

import owner_review_worker as worker


def write_exact(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("xb") as file:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
    except FileExistsError:
        if path.read_bytes() != data:
            raise ValueError("Existing file differs; review before replacing: " + str(path))


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--request", required=True)
    parser.add_argument("--repository", required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--ci-run", type=int, required=True)
    parser.add_argument("--ci-job", type=int, required=True)
    args = parser.parse_args()
    base = args.base.resolve(strict=True)
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", args.repository) or not re.fullmatch(r"[0-9a-f]{40}", args.candidate):
        raise ValueError("Invalid repository or candidate commit")
    scripts = Path(__file__).resolve().parent
    print("=== CODER-38: isolated worker checks ===", flush=True)
    subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", str(scripts), "-p", "test_owner_review_worker.py", "-v"], check=True)
    worker.engine_code(base / "fbm-coder-19/live_worker.py")
    if not (base / "models/Qwen3-Coder-30B-A3B-Instruct-Q8_0.gguf").is_file():
        raise ValueError("Verified Qwen model is missing")
    mounts = json.loads(subprocess.check_output(
        ["docker", "inspect", "-f", "{{json .Mounts}}", "ibis-ledger"], text=True, timeout=15))
    service = next(m for m in mounts if m["Destination"] == "/service")
    if service["Type"] != "bind" or service["RW"]:
        raise ValueError("Expected the read-only Ibis connector code directory")
    source_policy = Path(service["Source"]) / "sources.json"
    with tempfile.TemporaryDirectory(prefix="owner-review-preflight.", dir=base) as temp:
        temp = Path(temp)
        database = base / "owner-console/owner.sqlite"
        (temp / "owner-console").mkdir()
        with sqlite3.connect(database.as_uri() + "?mode=ro", uri=True) as source:
            with sqlite3.connect(temp / "owner-console/owner.sqlite") as target:
                source.backup(target)
            rows = source.execute("SELECT source FROM tasks WHERE request=? COLLATE BINARY", (args.request,)).fetchall()
        if len(rows) != 1:
            raise ValueError("Expected one exact owner task")
        evidence = (base / "owner-console" / rows[0][0]).resolve()
        if not evidence.is_relative_to((base / "owner-console").resolve()):
            raise ValueError("Owner evidence is outside the permitted ledger directory")
        copied_evidence = temp / "owner-console" / evidence.relative_to((base / "owner-console").resolve())
        copied_evidence.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(evidence, copied_evidence)
        target_policy = temp / "policy/sources.json"
        target_policy.parent.mkdir(parents=True)
        shutil.copyfile(source_policy, target_policy)
        ledger = worker.Ledger(temp, args.request, policy_file=target_policy)
        try:
            task, _, _ = ledger.snapshot()
        finally:
            ledger.db.close()
    print("PASS: installed launcher and owner task verified", flush=True)
    state = base / "owner-ci-review"
    runtime = state / "runtime" / ("owner_review_worker-" + worker.sha((scripts / "owner_review_worker.py").read_bytes())[:16] + ".py")
    write_exact(runtime, (scripts / "owner_review_worker.py").read_bytes())
    backup = state / "owner-before-worker.sqlite"
    if not backup.exists():
        with sqlite3.connect((base / "owner-console/owner.sqlite").as_uri() + "?mode=ro", uri=True) as source:
            with sqlite3.connect(backup) as target:
                source.backup(target)
    config = {"base": str(base), "state": str(state), "request": args.request,
              "repository": args.repository, "candidate": args.candidate,
              "ci_run": args.ci_run, "ci_job": args.ci_job, "policy_file": str(source_policy)}
    config_path = state / "config.json"
    write_exact(config_path, worker.encode(config) + b"\n")
    for path in (runtime, config_path):
        if any(c.isspace() for c in str(path)) or any(c in str(path) for c in ('"', "'", "%")):
            raise ValueError("Unsupported path characters in systemd command")
    unit = ("[Unit]\nDescription=Review one approved owner CI follow-up\n\n"
            "[Service]\nType=oneshot\n"
            f"ExecStart={sys.executable} -u {runtime} --config {config_path}\n"
            f"ExecStopPost={sys.executable} {runtime} --cleanup\n"
            "TimeoutStartSec=25min\nTimeoutStopSec=60s\nKillMode=control-group\nNice=10\n")
    unit_path = Path.home() / ".config/systemd/user/bmc-owner-ci-review.service"
    write_exact(unit_path, unit.encode())
    subprocess.run(["systemd-analyze", "--user", "verify", str(unit_path)], check=True)
    subprocess.run(["systemctl", "--user", "daemon-reload"], check=True)
    subprocess.run(["systemctl", "--user", "start", "--no-block", "bmc-owner-ci-review.service"], check=True)
    print("=== CODER-38 STARTED: owner review service launched ===")
    print("Task:", task["id"], "| request:", args.request)
    print("State:", state)
    print("Watch: journalctl --user -u bmc-owner-ci-review.service -f -n 30 --no-pager")
    print("Stop: systemctl --user stop bmc-owner-ci-review.service")


if __name__ == "__main__":
    main()
