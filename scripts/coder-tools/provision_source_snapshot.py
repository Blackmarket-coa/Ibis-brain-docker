"""Explicit owner preparation of a current, SHA-verified local source snapshot."""
import fcntl
import os
from pathlib import Path
import sys
import tempfile

from development_agent import source_snapshot as snap
from development_agent.fedora import read
from development_agent.prepared import require
from development_agent.scheduler import digest, encode
from development_agent.source_reads import CachedSource, SourceCooldown, ReadThrottled
from run_autonomous_development import HostGuard
from run_discovered_fbm import discovery_scope, private_dir
from run_staged_fbm import PublicSource


def prepare(state,source,cooldown,guard,*,download=snap.download):
    guard.check();cooldown.check()
    head=source.ref("main");commit=source.commit(head);tree=source.tree(commit["tree"]["sha"])
    require(tree["sha"]==commit["tree"]["sha"] and tree["truncated"] is False,"complete pinned source tree")
    inventory={r["path"]:r for r in tree["tree"] if r["type"]=="blob" and r["mode"]=="100644"}
    target=snap.location(state,head,tree["sha"])
    private_dir(target.parent)
    def current():
        guard.check();require(source.ref("main")==head,"source snapshot head changed")
    existing=snap.open_snapshot(state,head,tree["sha"],inventory)
    if existing is not None:
        existing.verify_all();current();return existing
    require(len(list(target.parent.iterdir()))<snap.MAX_SNAPSHOTS,"source snapshot retention limit; owner review required")
    paths=snap.selected(inventory)
    print(encode({"stage":"BF","state":"source_snapshot_preparing","base_commit":head,
                  "selected_paths":len(paths),"selected_bytes":sum(x["size"] for x in paths.values()),
                  "verified_repairs":0,"github_writes":False,"production_modified":False,
                  "deployment_authorized":False}),flush=True)
    with tempfile.TemporaryDirectory(prefix=".prepare-",dir=target.parent) as tmp:
        d=Path(tmp);snap.directory(d)
        archive=d/"source.tar.gz"
        # The explicit one-shot bulk read also uses the shared persisted
        # cooldown. No fallback to another network transport during throttle.
        info=cooldown.call(download,head,archive,guard.check)
        staged=d/"snapshot";private_dir(staged)
        snap.ingest(archive,staged,head,tree["sha"],inventory,info,guard.check)
        current()
        require(not target.exists() and not target.is_symlink(),"source snapshot already exists")
        os.rename(staged,target)
        fd=os.open(target.parent,os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
    return snap.open_snapshot(state,head,tree["sha"],inventory)


def main():
    os.umask(0o077)
    require(os.getuid()!=0 and sys.argv[1:]==["--owner-prepare"],"explicit non-root owner snapshot preparation required")
    base=(Path.home()/"llm-benchmark.r4fQz399").resolve(strict=True)
    state=base/"development-autonomous";private_dir(state)
    with (state/"controller.lock").open("a") as lease,(base/"fbm-coder-19/worker.lock").open("rb") as old:
        fcntl.flock(lease,fcntl.LOCK_EX|fcntl.LOCK_NB);fcntl.flock(old,fcntl.LOCK_EX|fcntl.LOCK_NB)
        _,permitted=discovery_scope(base);guard=HostGuard(base,permitted)
        cooldown=SourceCooldown(state/"source-cooldown.json")
        source=CachedSource(PublicSource(),state/"source-cache",cooldown)
        snapshot=prepare(state,source,cooldown,guard)
        m=snapshot.manifest
        print(encode({"stage":"BF","state":"source_snapshot_ready","base_commit":m["head"],"tree":m["tree"],
                      "paths":m["paths"],"objects":len(m["objects"]),"bytes":m["bytes"],
                      "archive_bytes":m["archive_bytes"],"manifest_sha256":digest(read(snapshot.root/"manifest.json")),
                      "verified_repairs":0,"github_writes":False,"production_modified":False,
                      "deployment_authorized":False}),flush=True)


if __name__=="__main__":
    try:main()
    except ReadThrottled as exc:
        print(encode({"stage":"BF","state":"source_snapshot_deferred","retry_after_epoch":exc.until,
                      "status":exc.status,"verified_repairs":0,"github_writes":False,
                      "deployment_authorized":False,"production_modified":False}),flush=True)
        raise SystemExit(75)
