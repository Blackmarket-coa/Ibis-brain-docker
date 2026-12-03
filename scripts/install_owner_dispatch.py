"""Upgrade only Ibis task services; install one bounded owner queue timer."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess as sp
import sys
import tempfile
import time

import owner_review_worker as common
from followups import schema

OLD_CORE = "aef09265bce255d3ceaaecc9797e4f3b40f8c4502928300b5ea84282322afc17"
OLD_API = "b866e6a55db26dc3e1a1e8901e454a94d96af5548ac012f662a96adf24aa15ff"
OLD_ROUTES = "f67ed8cc829aa6b7df62d978023cc351a56d9add8af0090623f4c9c2d9d579ee"
IMAGE = "ghcr.io/open-webui/open-webui@sha256:f5c36d2d6c39fa6dac100ef6907d741b9571ab3d7be2368a06fa6fc13c35e25f"


def docker(*args, **kwargs):
    return sp.run(["docker", *args], check=True, text=True, capture_output=True,
                  timeout=kwargs.pop("timeout", 60), **kwargs).stdout


def publish(path, data):
    fd, temporary = tempfile.mkstemp(prefix=".owner-dispatch-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as out:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
        if path.exists():
            shutil.copystat(path, temporary)
        os.utime(temporary, None)
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def app_update(original, routes):
    marker = b"# IBIS_OWNER_FOLLOWUPS_V1\n"
    if original.count(marker) != 1:
        raise ValueError("Expected the installed V1 connector; inspect before updating")
    prefix, old = original.split(marker)
    if common.sha(marker + old) != OLD_ROUTES:
        raise ValueError("Connector additions changed since the inspected version")
    desired = prefix + routes
    compile(desired, "app.py", "exec")
    return desired


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", type=Path, required=True)
    args = parser.parse_args()
    base = args.base.resolve(strict=True)
    scripts = Path(__file__).resolve().parent
    with (base / ".owner-dispatch-install.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for unit in ("bmc-owner-ci-review.service", "bmc-fbm-version-worker.service", "bmc-owner-task-dispatch.service"):
            state = sp.run(["systemctl", "--user", "show", "-p", "ActiveState", "--value", unit],
                           text=True, capture_output=True, timeout=10).stdout.strip()
            if state in ("active", "activating", "deactivating"):
                raise ValueError("Worker is active; rerun after it finishes: " + unit)
        if shutil.disk_usage(base).free < 40 * 1024**3:
            raise ValueError("Existing 40 GiB reserve crossed")
        common.engine_code(base / "fbm-coder-19/live_worker.py")
        if not (base / "models/Qwen3-Coder-30B-A3B-Instruct-Q8_0.gguf").is_file():
            raise ValueError("Verified Qwen model missing")
        mounts = json.loads(docker("inspect", "-f", "{{json .Mounts}}", "ibis-ledger"))
        service = next(m for m in mounts if m["Destination"] == "/service")
        if service["Type"] != "bind" or service["RW"]:
            raise ValueError("Expected read-only connector mount")
        service = Path(service["Source"])
        mounts = json.loads(docker("inspect", "-f", "{{json .Mounts}}", "ibis-followup-writer"))
        writer = next(m for m in mounts if m["Destination"] == "/writer")
        if writer["Type"] != "bind" or writer["RW"]:
            raise ValueError("Expected read-only private writer code mount")
        writer = Path(writer["Source"])
        app = service / "app.py"
        originals = {writer / "followups.py": (writer / "followups.py").read_bytes(),
                     writer / "writer_api.py": (writer / "writer_api.py").read_bytes(), app: app.read_bytes()}
        if common.sha(originals[writer / "followups.py"]) != OLD_CORE or common.sha(originals[writer / "writer_api.py"]) != OLD_API:
            raise ValueError("Installed writer differs from the tested original; no files changed")
        replacements = {writer / "followups.py": (scripts / "followups.py").read_bytes(),
                        writer / "writer_api.py": (scripts / "writer_api.py").read_bytes(),
                        app: app_update(originals[app], (scripts / "connector_followups.py").read_bytes())}
        print("=== CODER-40: verify isolated queue and task-control checks ===", flush=True)
        docker("run", "--rm", "--pull=never", "--network=none", "--read-only", "--cap-drop=ALL",
               "--security-opt", "no-new-privileges", "--security-opt", "label=disable",
               "--user", f"{os.getuid()}:{os.getgid()}", "--cpus=2", "--memory=1g", "--memory-swap=1g",
               "--pids-limit=96", "--tmpfs", "/tmp:rw,nosuid,nodev,size=256m",
               "--mount", f"type=bind,src={scripts},dst=/src,readonly", "--entrypoint", "python", IMAGE,
               "-B", "-m", "unittest", "discover", "-s", "/src", "-p", "test_owner*.py", "-v", timeout=120)
        probe_source = (scripts / "probe_owner_connector.py").read_text()
        def probe(mode):
            return json.loads(docker("exec", "-i", "ibis-webui", "python", "-B", "-", mode, input=probe_source))
        before = probe("before")
        state = base / "owner-task-dispatch"
        state.mkdir(exist_ok=True)
        backup = Path(tempfile.mkdtemp(prefix="install.", dir=state))
        database = base / "owner-console/owner.sqlite"
        with sqlite3.connect(database.as_uri() + "?mode=ro", uri=True) as source:
            with sqlite3.connect(backup / "owner-before-dispatch.sqlite") as target:
                source.backup(target)
        files = [p for p in scripts.rglob("*") if p.is_file() and "__pycache__" not in p.parts]
        manifest = {str(p.relative_to(scripts)): common.sha(p.read_bytes()) for p in files}
        runtime = state / "runtime" / common.sha(common.encode(manifest))[:20]
        runtime.mkdir(parents=True, exist_ok=True)
        for path in files:
            destination = runtime / path.relative_to(scripts)
            destination.parent.mkdir(parents=True, exist_ok=True)
            if destination.exists() and destination.read_bytes() != path.read_bytes():
                raise ValueError("Pinned runtime path differs")
            publish(destination, path.read_bytes())
        config = {"base": str(base), "policy_file": str(service / "sources.json"),
                  "trusted_tests": {p.name: common.sha(p.read_bytes()) for p in (runtime / "mobile-tests").iterdir()}}
        config_path = runtime / "dispatch-config.json"
        publish(config_path, common.encode(config) + b"\n")
        if any(c.isspace() or c in "\"'%" for c in str(runtime)):
            raise ValueError("Unsupported systemd path")
        unit_dir = Path.home() / ".config/systemd/user"
        unit_dir.mkdir(parents=True, exist_ok=True)
        unit = unit_dir / "bmc-owner-task-dispatch.service"
        timer = unit_dir / "bmc-owner-task-dispatch.timer"
        if unit.exists() or timer.exists():
            raise ValueError("Dispatcher units already exist; inspect rather than replace")
        unit_data = ("[Unit]\nDescription=Execute one qualified owner coding task\n\n[Service]\nType=oneshot\n"
            f"ExecStart={sys.executable} -u {runtime / 'owner_task_dispatch.py'} --config {config_path}\n"
            f"ExecStopPost={sys.executable} {runtime / 'owner_task_dispatch.py'} --cleanup\n"
            "TimeoutStartSec=25min\nTimeoutStopSec=60s\nKillMode=control-group\nNice=10\n")
        timer_data = ("[Unit]\nDescription=Check qualified owner coding queue every minute\n\n[Timer]\n"
                      "OnActiveSec=10s\nOnUnitInactiveSec=60s\nAccuracySec=5s\nUnit=bmc-owner-task-dispatch.service\n\n"
                      "[Install]\nWantedBy=timers.target\n")
        changed = []
        try:
            with sqlite3.connect(database) as db:
                schema(db)
            for index, (path, data) in enumerate(replacements.items()):
                if path.read_bytes() != originals[path]:
                    raise ValueError("Installed service changed during preflight")
                (backup / (str(index) + "-" + path.name)).write_bytes(originals[path])
                publish(path, data)
                changed.append(path)
            docker("restart", "-t", "5", "ibis-followup-writer")
            docker("restart", "-t", "5", "ibis-ledger")
            for attempt in range(15):
                try:
                    after = probe("after")
                    break
                except (sp.CalledProcessError, ValueError):
                    if attempt == 14:
                        raise
                    time.sleep(2)
            if before != after:
                raise ValueError("Existing task/report contents changed; inspect before continuing")
            publish(unit, unit_data.encode())
            publish(timer, timer_data.encode())
            sp.run(["systemd-analyze", "--user", "verify", str(unit), str(timer)], check=True, timeout=30)
            sp.run(["systemctl", "--user", "daemon-reload"], check=True, timeout=30)
            sp.run(["systemctl", "--user", "start", "bmc-owner-task-dispatch.service"], check=True, timeout=60)
            sp.run(["systemctl", "--user", "enable", "--now", timer.name], check=True, timeout=30)
        except BaseException:
            sp.run(["systemctl", "--user", "disable", "--now", timer.name], capture_output=True, timeout=30)
            sp.run(["systemctl", "--user", "stop", unit.name], capture_output=True, timeout=60)
            unit.unlink(missing_ok=True)
            timer.unlink(missing_ok=True)
            sp.run(["systemctl", "--user", "daemon-reload"], capture_output=True, timeout=30)
            for path in reversed(changed):
                if path.read_bytes() != replacements[path]:
                    raise RuntimeError("Concurrent service change; inspect backup: " + str(backup))
                publish(path, originals[path])
            docker("restart", "-t", "5", "ibis-followup-writer")
            docker("restart", "-t", "5", "ibis-ledger")
            raise
        (backup / "verification.json").write_bytes(common.encode(after) + b"\n")
        print("PASS: existing tasks and reports preserved; authenticated controls verified")
        print("=== CODER-40 READY: qualified owner queue dispatcher installed ===")
        print("Evidence:", backup)
        print("Global pause: touch", state / "PAUSED")
        print("Logs: journalctl --user -u bmc-owner-task-dispatch.service -n 40 --no-pager")
        print("Next: refresh the Ibis Owner Ledger connection and create the supported phone task.")


if __name__ == "__main__":
    main()
