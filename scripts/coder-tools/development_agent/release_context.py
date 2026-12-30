"""Owner-only, local, prospective Docker context preparation.

Archives contain the exact complete committed application subtree, including
owner-only differences where applicable. They stay under the owner's private
release-context directory, never enter scheduler/model inputs and are not
published. No Docker build, deployment, image attribution or repair authority.
"""
import fcntl
import hashlib
import os
from pathlib import Path
import selectors
import subprocess
import sys
import tarfile
import time

from . import local_git_source as local
from .draft_publisher import REPO
from .fedora import seal
from .prepared import require
from .scheduler import encode
from .source_reads import private_file

ROLES = ("backend", "storefront", "vendor-panel", "admin-panel")
DIRECTORY = "owner-release-context-v1"
MAX_PAYLOAD = 384 * 2**20
MAX_TAR = 512 * 2**20
MAX_ROWS = 20000
DEADLINE = 180
CHUNK = 2**20


def safe_path(path):
    return (type(path) is str and path and len(path.encode("utf-8")) <= 1024
            and "\\" not in path
            and all(ord(c) >= 32 and ord(c) != 127 for c in path)
            and all(p not in ("", ".", "..") and p.lower() != ".git" for p in path.split("/")))


def context_rows(tree, role):
    require(role in ROLES, "approved application build context required")
    require(tree["truncated"] is False and local.SHA.fullmatch(tree["sha"]), "complete source tree required")
    root = [row for row in tree["tree"] if row["path"] == role]
    require(len(root) == 1 and root[0]["type"] == "tree" and root[0]["mode"] == "040000"
            and local.SHA.fullmatch(root[0]["sha"]), "application subtree identity")
    rows, size = {}, 0
    for row in tree["tree"]:
        if not row["path"].startswith(role+"/"):
            continue
        rel = row["path"][len(role)+1:]
        require(safe_path(rel) and rel not in rows and len(rows) < MAX_ROWS
                and local.SHA.fullmatch(row["sha"]), "application context path bound")
        if row["type"] == "tree":
            require(row["mode"] == "040000", "application directory mode")
            rows[rel] = {"type": "tree"}
        else:
            require(row["type"] == "blob" and row["mode"] in ("100644", "100755")
                    and type(row["size"]) is int and 0 <= row["size"] <= MAX_PAYLOAD,
                    "application context must contain only regular committed files")
            size += row["size"]
            require(size <= MAX_PAYLOAD, "application context payload bound")
            rows[rel] = {"type": "blob", "mode": row["mode"], "sha": row["sha"], "size": row["size"]}
    require("Dockerfile" in rows and rows["Dockerfile"]["type"] == "blob"
            and rows["Dockerfile"]["size"] > 0, "exact tracked Dockerfile required")
    return root[0]["sha"], rows, size


def archive(source, tree_id, destination, current):
    """Stream the exact pinned Git subtree to a private tar; no extraction."""
    require(local.SHA.fullmatch(tree_id), "application archive tree identity")
    cmd = [local.GIT, "--no-replace-objects", "-c", "safe.directory="+str(source.repo),
           "-c", "protocol.allow=never", "-c", "core.hooksPath=/dev/null",
           "-c", "tar.umask=0022", "--git-dir="+str(source.repo),
           "archive", "--format=tar", tree_id]
    env = {"PATH": "/usr/bin:/bin", "HOME": "/nonexistent", "LANG": "C",
           "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
           "GIT_NO_LAZY_FETCH": "1", "GIT_TERMINAL_PROMPT": "0",
           "GIT_OPTIONAL_LOCKS": "0", "GIT_ATTR_NOSYSTEM": "1"}
    current()
    size, h = 0, hashlib.sha256()
    with destination.open("xb") as f, subprocess.Popen(cmd, env=env, cwd="/",
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
        os.fchmod(f.fileno(), 0o600)
        try:
            with selectors.DefaultSelector() as selector:
                selector.register(proc.stdout, selectors.EVENT_READ)
                deadline = time.monotonic()+DEADLINE
                while True:
                    remaining = deadline-time.monotonic()
                    require(remaining>0 and selector.select(remaining), "application archive deadline")
                    chunk = os.read(proc.stdout.fileno(), min(CHUNK, MAX_TAR+1-size))
                    if not chunk:
                        break
                    size += len(chunk)
                    require(size <= MAX_TAR, "application archive byte bound")
                    h.update(chunk)
                    f.write(chunk)
                    if size % (8*CHUNK) < len(chunk):
                        current()
            require(proc.wait(timeout=max(0.1,deadline-time.monotonic())) == 0 and size>0,
                    "application archive unavailable")
            f.flush()
            os.fsync(f.fileno())
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
    current()
    return h.hexdigest(), size


def verify_archive(path, rows, archive_info, current=lambda:None):
    """Require all and only exact Git files/directories; never extract."""
    private_file(path)
    require(type(archive_info) is tuple and len(archive_info)==2, "application archive receipt")
    h, size = hashlib.sha256(), 0
    with path.open("rb") as f:
        while chunk := f.read(CHUNK):
            size += len(chunk)
            require(size <= MAX_TAR, "application archive byte bound")
            h.update(chunk)
            if size % (8*CHUNK) < len(chunk):
                current()
        require((h.hexdigest(), size) == archive_info and size>0, "application archive changed")
        f.seek(0)
        seen = set()
        with tarfile.open(fileobj=f, mode="r:") as tar:
            for member in tar:
                name = member.name.rstrip("/") if member.isdir() else member.name
                require(safe_path(name) and name in rows and name not in seen
                        and len(seen) < MAX_ROWS, "application archive unexpected path")
                row = rows[name]
                seen.add(name)
                if row["type"] == "tree":
                    require(member.isdir() and not member.issparse(), "application archive directory mismatch")
                    continue
                require(member.isreg() and not member.issparse() and member.size == row["size"]
                        and bool(member.mode & 0o111) == (row["mode"] == "100755"),
                        "application archive file metadata mismatch")
                reader = tar.extractfile(member)
                require(reader is not None, "application archive file missing")
                blob = hashlib.sha1(b"blob "+str(member.size).encode()+b"\0")
                total = 0
                with reader:
                    while chunk := reader.read(CHUNK):
                        total += len(chunk)
                        require(total <= member.size, "application archive file bound")
                        blob.update(chunk)
                    require(total == row["size"] and blob.hexdigest() == row["sha"],
                            "application archive Git blob mismatch")
                if len(seen)%256 == 0:
                    current()
        require(seen == set(rows), "application archive incomplete tracked context")
        # Verify the actual closed archive bytes again after reading members.
        f.seek(0)
        require(hashlib.file_digest(f,"sha256").hexdigest() == archive_info[0],
                "application archive changed during validation")
    current()


def prepare(root, source, head, tree, role, current, *, writer=archive):
    subtree, rows, size = context_rows(tree, role)
    require(local.SHA.fullmatch(head) and source.private, "private local source authority required")
    for name in ("intent.json", "context.tar", "context-receipt.json"):
        path = root/name
        require(not path.exists() and not path.is_symlink(), "application context already started; never overwrite")
    record = {"schema": 1, "repository": REPO, "head": head, "tree": tree["sha"],
              "role": role, "context_tree": subtree, "dockerfile": "Dockerfile",
              "dockerfile_blob": rows["Dockerfile"]["sha"], "files": sum(r["type"]=="blob" for r in rows.values()),
              "payload_bytes": size, "private_context_paths": sum(p.startswith(role+"/") for p in source.excluded),
              "build_authorized": False, "deployment_authorized": False, "github_writes": False}
    current()
    seal(root/"intent.json", record)
    info = writer(source, subtree, root/"context.tar", current)
    verify_archive(root/"context.tar", rows, info, current)
    record.update(context_sha256=info[0], context_bytes=info[1])
    current()
    seal(root/"context-receipt.json", record)
    return record


def main():
    require(os.getuid()!=0 and len(sys.argv)>=3 and sys.argv[1]=="--owner-prepare"
            and len(set(sys.argv[2:]))==len(sys.argv[2:]) and set(sys.argv[2:])<=set(ROLES),
            "explicit non-root application context preparation required")
    os.umask(0o077)
    from run_discovered_fbm import discovery_scope, private_dir
    from run_autonomous_development import HostGuard
    base = (Path.home()/"llm-benchmark.r4fQz399").resolve(strict=True)
    state = base/"development-autonomous"
    private_dir(state)
    with (state/"controller.lock").open("a") as lease, (base/"fbm-coder-19/worker.lock").open("rb") as old:
        fcntl.flock(lease,fcntl.LOCK_EX|fcntl.LOCK_NB)
        fcntl.flock(old,fcntl.LOCK_EX|fcntl.LOCK_NB)
        _, permitted = discovery_scope(base)
        guard = HostGuard(base, permitted)
        source = local.approved()
        require(source is not None and source.private, "owner-enrolled private source required")
        head = source.ref("main")
        tree = source.tree(source.commit(head)["tree"]["sha"])
        # Preflight every requested role before creating its private artifact.
        for role in sys.argv[2:]:
            context_rows(tree, role)
        def current():
            guard.check()
            require(source.ref("main")==head, "application context source changed")
        parent = base/DIRECTORY
        private_dir(parent)
        parent = parent/head
        private_dir(parent)
        for role in sys.argv[2:]:
            guard.check(initial=True)
            root = parent/role
            private_dir(root)
            record = prepare(root, source, head, tree, role, current)
            # No private head, context/digest identities, path list or content.
            print(encode({"stage":"BF", "state":"owner_release_context_ready", "role":role,
                          **{k:record[k] for k in ("files","payload_bytes","context_bytes","private_context_paths",
                             "build_authorized","deployment_authorized","github_writes")},
                          "production_modified":False, "verified_repairs":0}),flush=True)


if __name__ == "__main__":
    main()
