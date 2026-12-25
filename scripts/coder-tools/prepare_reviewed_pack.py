"""Prepare an already reviewed, pinned issue recipe; no approval or inference."""
import argparse
import base64
import fcntl
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from development_agent.draft_publisher import blob_sha, leaves
from development_agent.isolated_checks import NodeImageChecks
from development_agent.prepared import PreparedWork, require, strict_json
from development_agent.qualified_queue import load_catalog, queue_rows, signal_for
from development_agent.scheduler import digest, encode
from propose_qualified_pack import propose
from run_discovered_fbm import private_dir
from run_development_queue import current_issue
from run_staged_fbm import PublicSource, frozen, IMAGE
from development_agent.discovery import PublicGitHub


def render(recipe, blobs, harness):
    tasks = []
    for t in recipe["tasks"]:
        raw = blobs[t["id"]]
        require(blob_sha(raw) == t["blob"], "source pin mismatch")
        anchor = t["anchor"].encode()
        require(anchor and raw.count(anchor) == 1, "unique edit anchor required")
        choices = {k: raw.replace(anchor, v.encode(), 1) for k, v in t["choices"].items()}
        tasks.append({"id": t["id"], "path": t["path"],
                      "base": base64.b64encode(raw).decode(), "requirements": t["requirements"],
                      "choices": {k: base64.b64encode(v).decode() for k, v in choices.items()},
                      "reference": t["reference"], "reviewed": t["reviewed"], "checks": t["checks"]})
    return {"request": signal_for(recipe["issue"])["request"], "base_commit": recipe["base_commit"],
            "capacity": len(tasks), "image": IMAGE, "harness_sha256": digest(harness),
            "tasks": tasks, "integration_checks": recipe["integration_checks"]}


def guard(base, expected=None):
    for part in ("fbm-coder-19", "owner-task-dispatch"):
        require((base/part/"PAUSED").is_file(), "legacy worker pause missing")
    require(subprocess.check_output(["getenforce"], text=True).strip() == "Enforcing", "SELinux required")
    running = sorted(subprocess.check_output(["docker","ps","-q","--no-trunc"], text=True).splitlines())
    require(expected is None or expected == running, "production container set changed")
    ram = int(next(x.split()[1] for x in Path("/proc/meminfo").read_text().splitlines()
                   if x.startswith("MemAvailable:"))) / 1024**2
    require(ram >= 40 and shutil.disk_usage(base).free / 2**30 >= 46, "lab resource floor")
    return running


def main(issue):
    os.umask(0o077)
    require(os.getuid() != 0, "run as ordinary operator")
    base = (Path.home()/"llm-benchmark.r4fQz399").resolve(strict=True)
    queue = base/"development-qualified-queue"
    directory = Path(__file__).resolve().parent/"qualified-packs"/str(issue)
    recipe = strict_json((directory/"recipe.json").read_bytes())
    harness = (directory/"test.mjs").read_bytes()
    require(recipe["issue"] == issue, "recipe issue mismatch")
    entry = {"issue": issue, "base_commit": recipe["base_commit"]}
    request = signal_for(issue)["request"]
    packdir = queue/"packs"/request
    with (queue/"dispatcher.lock").open("a") as dispatch, (base/"fbm-coder-19/worker.lock").open("rb") as worker:
        fcntl.flock(dispatch, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fcntl.flock(worker, fcntl.LOCK_EX | fcntl.LOCK_NB)
        running = guard(base)
        row = queue_rows(base/"owner-console/owner.sqlite").get(request)
        require(row and row["status"] == "paused" and not row["admitted"], "discovery not eligible")
        before, catalog = load_catalog()
        api = PublicSource()
        issues = PublicGitHub()
        current_issue(entry, issues, api)
        commit = api.commit(recipe["base_commit"])
        require(commit["sha"] == recipe["base_commit"], "commit identity")
        tree = leaves(api, commit["tree"]["sha"])
        blobs = {}
        for t in recipe["tasks"]:
            require(tree.get(t["path"]) == ("100644","blob",t["blob"]), "exact source path pin")
            blobs[t["id"]] = api.blob(t["blob"])
        pack = render(recipe, blobs, harness)
        private_dir(packdir)
        raw = encode(pack).encode()
        frozen(packdir/"pack.json", raw)
        frozen(packdir/"test.mjs", harness)
        work = PreparedWork(packdir, digest(raw), None, NodeImageChecks(packdir, IMAGE, digest(harness)))
        try:
            pre = work.prepare()
            current_issue(entry, issues, api)
        finally:
            guard(base, running)
        require(load_catalog()[0] == before, "catalog changed; reconcile")
        candidate = propose(issue, base, catalog)
        # Unique evidence per proposal, no root access.
        out = Path(tempfile.mkdtemp(prefix="catalog-proposal-", dir=queue))
        frozen(out/"before.json", before)
        frozen(out/"candidate.json", encode(candidate).encode())
        print(json.dumps({"issue": issue, "request": request,
                          "red_green": {n:[sum(pre["baseline"]["checks"][n].values()),
                                           sum(pre["reference"]["checks"][n].values())]
                                        for n in work.tasks},
                          "integration": all(pre["reference"]["checks"]["integration"].values()),
                          "catalog_before": str(out/"before.json"), "catalog_candidate": str(out/"candidate.json"),
                          "pack_sha256": digest(raw), "harness_sha256": digest(harness),
                          "new_inference": 0, "approval_installed": False}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("issue", type=int)
    main(parser.parse_args().issue)
