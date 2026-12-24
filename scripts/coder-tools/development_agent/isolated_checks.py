"""Trusted, pinned Node harness in an existing local dependency image.

No pull, production mount, model credentials or arbitrary model code/commands.
The caller must hold the shared worker lease and apply the production guard;
FedoraWaveRunner already does so during grade. Preflight/final tests must use
the same guard/lease wrapper separately.
"""
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from .fedora import read
from .scheduler import digest, encode

MAX_OUTPUT = 2**20


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def command(args, timeout):
    # Trusted harness and finite trusted alternatives only. No shell, no stdin.
    with tempfile.TemporaryFile() as out:
        result = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=out,
                                stderr=subprocess.STDOUT, timeout=timeout, check=False)
        out.seek(0)
        raw = out.read(MAX_OUTPUT + 1)
    require(len(raw) <= MAX_OUTPUT, "oversized test command response")
    require(result.returncode == 0, "isolated command failed: " + args[1])
    return raw


class NodeImageChecks:
    def __init__(self, directory, image, harness_sha256, *, run=command):
        self.root = Path(directory).resolve(strict=True)
        require(self.root.is_dir() and self.root.stat().st_uid == os.getuid()
                and self.root.stat().st_mode & 0o077 == 0, "private test pack required")
        require(type(image) is str and re.fullmatch(r"sha256:[0-9a-f]{64}", image)
                and type(harness_sha256) is str and re.fullmatch(r"[0-9a-f]{64}", harness_sha256),
                "pinned local dependency image and harness required")
        self.identity = {"image":image,"harness_sha256":harness_sha256}
        self.run = run

    def __call__(self, snapshot):
        image = self.identity["image"]
        harness = read(self.root / "test.mjs")
        require(digest(harness) == self.identity["harness_sha256"], "harness changed")
        require(type(snapshot) is dict and 1 <= len(snapshot) <= 2
                and set(snapshot) <= {"A","B"}
                and all(type(raw) is bytes and 0 < len(raw) <= 2**20 for raw in snapshot.values()),
                "bounded snapshot")
        info = json.loads(self.run(["docker","image","inspect",image], 15))
        require(type(info) is list and len(info) == 1 and info[0]["Id"] == image
                and not info[0]["Config"].get("Volumes"), "unsafe local image")
        dependency_root = info[0]["Config"].get("WorkingDir") or "/app"
        require(type(dependency_root) is str and re.fullmatch(r"/[A-Za-z0-9_./-]+", dependency_root),
                "dependency root")
        with tempfile.TemporaryDirectory(prefix="checks-", dir=self.root) as tmp:
            d = Path(tmp)
            require(re.fullmatch(r"/[A-Za-z0-9_./-]+", str(d)), "unsafe mount location")
            for n,raw in snapshot.items():
                (d / (n+".txt")).write_bytes(raw)
            (d / "test.mjs").write_bytes(harness)
            (d / "request.json").write_text(encode({n:digest(raw) for n,raw in snapshot.items()}))
            label = "ibis.development.check=" + d.name
            # The only host mount is a freshly created private test input dir.
            # --pull=never and exact image id prevent dependency changes.
            cmd = ["docker","create","--pull=never","--label",label,
                   "--network","none","--read-only","--no-healthcheck","--restart","no",
                   "--cap-drop","ALL","--security-opt","no-new-privileges","--pids-limit","64",
                   "--memory","1g","--memory-swap","1g","--cpuset-cpus","0-1",
                   "--user",f"{os.getuid()}:{os.getgid()}","--tmpfs","/tmp:rw,nosuid,nodev,noexec,size=96m",
                   "--log-driver","none","-e","TZ=UTC","-v",str(d)+":/lab:ro,Z",
                   "--workdir","/lab","--entrypoint","node",image,
                   "--max-old-space-size=512","/lab/test.mjs","/lab",dependency_root]
            cid = self.run(cmd, 30).decode().strip()
            require(re.fullmatch(r"[0-9a-f]{64}", cid), "uncertain container creation; reconcile operator-side")
            try:
                raw = self.run(["docker","start","-a",cid], 90)
                result = json.loads(self.run(["docker","container","inspect",cid], 15))
                require(type(result) is list and len(result) == 1 and result[0]["Id"] == cid
                        and result[0]["Image"] == image and result[0]["State"]["Running"] is False
                        and result[0]["State"]["ExitCode"] == 0
                        and result[0]["Config"]["Labels"].get("ibis.development.check") == d.name,
                        "test container closure")
            finally:
                # Only the full ID returned from this invocation's create.
                self.run(["docker","rm","-f",cid], 20)
            lines = [line[len(b"IBIS_CHECK="):] for line in raw.splitlines() if line.startswith(b"IBIS_CHECK=")]
            require(len(lines) == 1, "unique independent test receipt required")
            from .prepared import strict_json
            return strict_json(lines[0])
