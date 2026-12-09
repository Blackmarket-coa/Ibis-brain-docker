"""CODER-67: acquire exact public GGUF shards; never start inference or change services."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import tempfile
import time
from urllib.request import Request, urlopen

REPO = "Qwen/Qwen3-Coder-Next-GGUF"
REVISION = "b82fb7382639d97b38fa7672e526c760c2fb358e"
QUANT = "Qwen3-Coder-Next-Q4_K_M"
PINS = (
    (15524827040, "6bcfc9f9c37901eeb92172e2ab871224dab36a453d263bcb2547f737409534da"),
    (14872168352, "817def0691ee9d08bf3dc4444be7aed29c9e52091e8fa9d97901ce7e7f6f01d3"),
    (14503294496, "23aa634d47dca9b4ca3ea249384e6f01951b24c83cdc076f37f6f43d6c99883f"),
    (3510702144, "249c768cc5f130dc731567d6edcbdacc48e14dec9e02c5dbe2b2185d2c5bdb2b"),
)
RESERVE = 40 * 1024**3
HEADROOM = 6 * 1024**3
BLOCK = 8 * 1024**2


def artifacts():
    return [{"name": f"{QUANT}-{i:05d}-of-00004.gguf", "size": size,
             "sha256": digest,
             "url": f"https://huggingface.co/{REPO}/resolve/{REVISION}/{QUANT}/"
                    f"{QUANT}-{i:05d}-of-00004.gguf"}
            for i, (size, digest) in enumerate(PINS, 1)]


def regular(path):
    s = path.lstat()
    if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1:
        raise ValueError("Expected one regular, non-linked file")
    return s.st_size


def safe_directory(path):
    if path.resolve(strict=True) != path or not path.is_dir():
        raise ValueError("Directory path contains a symlink or is not a directory")


def private_open(path, flags):
    fd = os.open(path, flags | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    s = os.fstat(fd)
    if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1:
        os.close(fd)
        raise ValueError("Expected one regular, non-linked file")
    return fd


def guard(base, destination, remaining=0):
    safe_directory(base)
    safe_directory(destination)
    for name in ("owner-task-dispatch/PAUSED", "fbm-coder-19/PAUSED"):
        p = base / name
        if p.resolve(strict=True) != p:
            raise ValueError("Pause flag path contains a symlink")
        regular(p)
    if shutil.disk_usage(destination).free < RESERVE + HEADROOM + remaining:
        raise ValueError("Insufficient disk for remaining bytes plus 40 GiB reserve and 6 GiB headroom")


def hash_file(path, check):
    digest = hashlib.sha256()
    with os.fdopen(private_open(path, os.O_RDONLY), "rb") as source:
        before = os.fstat(source.fileno())
        for block in iter(lambda: source.read(BLOCK), b""):
            check()
            digest.update(block)
        after = os.fstat(source.fileno())
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    if any(getattr(before, f) != getattr(after, f) for f in fields):
        raise ValueError("Artifact changed during verification")
    return digest.hexdigest()


def remaining_bytes(destination, specs):
    remaining = 0
    for spec in specs:
        target = destination / spec["name"]
        partial = destination / (spec["name"] + ".part")
        if target.exists() or target.is_symlink():
            if regular(target) != spec["size"]:
                raise ValueError("Existing artifact size differs; no file overwritten")
            if partial.exists() or partial.is_symlink():
                raise ValueError("Both final and partial artifact exist; inspect without deleting")
        else:
            size = regular(partial) if partial.exists() or partial.is_symlink() else 0
            if size > spec["size"]:
                raise ValueError("Partial artifact exceeds pinned size")
            remaining += spec["size"] - size
    return remaining


def transfer(spec, destination, check, opener=urlopen):
    target = destination / spec["name"]
    partial = destination / (spec["name"] + ".part")
    check()
    if target.exists() or target.is_symlink():
        if regular(target) != spec["size"] or hash_file(target, check) != spec["sha256"]:
            raise ValueError("Existing artifact differs; no file overwritten")
        return "verified-existing"
    fd = private_open(partial, os.O_RDWR | os.O_CREAT)
    try:
        with os.fdopen(fd, "r+b", buffering=0) as output:
            offset = os.fstat(output.fileno()).st_size
            if offset > spec["size"]:
                raise ValueError("Partial artifact exceeds pinned size")
            output.seek(offset)
            if offset < spec["size"]:
                headers = {"User-Agent": "BMC-local-model-acquisition/67", "Accept-Encoding": "identity"}
                if offset:
                    headers["Range"] = f"bytes={offset}-"
                with opener(Request(spec["url"], headers=headers), timeout=45) as response:
                    if not response.geturl().startswith("https://"):
                        raise ValueError("Download redirect is not HTTPS")
                    expected_status = 206 if offset else 200
                    if response.status != expected_status:
                        raise ValueError("Unexpected download status; partial preserved")
                    if offset and response.headers.get("Content-Range") != f"bytes {offset}-{spec['size']-1}/{spec['size']}":
                        raise ValueError("Resume range differs; partial preserved")
                    length = response.headers.get("Content-Length")
                    if length is not None and int(length) != spec["size"] - offset:
                        raise ValueError("Download length differs from pinned size")
                    if response.headers.get("Content-Encoding", "identity") != "identity":
                        raise ValueError("Unexpected content encoding")
                    last_log = time.monotonic()
                    while offset < spec["size"]:
                        check()
                        block = response.read(min(BLOCK, spec["size"] - offset))
                        if not block:
                            raise ValueError("Incomplete download; partial retained for a later resume")
                        written = output.write(block)
                        if written != len(block):
                            raise ValueError("Short local write")
                        offset += written
                        if time.monotonic() - last_log >= 30:
                            print(f"{spec['name']}: {offset}/{spec['size']} bytes", flush=True)
                            last_log = time.monotonic()
                    if response.read(1):
                        raise ValueError("Download exceeds pinned size")
            os.fsync(output.fileno())
        if regular(partial) != spec["size"] or hash_file(partial, check) != spec["sha256"]:
            raise ValueError("Artifact digest mismatch; partial retained and never published")
        check()
        # Hard-link publication fails if a final file appeared; no existing file is overwritten.
        os.link(partial, target, follow_symlinks=False)
        partial.unlink()
        directory_fd = os.open(destination, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
        return "downloaded-and-verified"
    except BaseException:
        # Partial bytes remain owned by this acquisition, never treated as qualified weights.
        raise


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True, type=Path)
    args = parser.parse_args()
    base = args.base.absolute()
    safe_directory(base)
    models = base / "models"
    safe_directory(models)
    guard(base, models)
    destination = models / QUANT
    if not destination.exists():
        destination.mkdir(mode=0o700)
    safe_directory(destination)
    specs = artifacts()
    lock_path = base / "fbm-coder-19/worker.lock"
    if lock_path.parent.resolve(strict=True) != lock_path.parent:
        raise ValueError("Worker lock parent is not canonical")
    with os.fdopen(private_open(lock_path, os.O_RDWR | os.O_CREAT), "r+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        guard(base, destination, remaining_bytes(destination, specs))
        evidence_root = base / "coder-tools"
        safe_directory(evidence_root)
        work = Path(tempfile.mkdtemp(prefix="model-acquisition.", dir=evidence_root))
        print("=== CODER-67: pinned model acquisition only ===", flush=True)
        print("Evidence:", work, flush=True)
        report = {"stage": "coder-next-acquisition-67", "passed": False,
                  "models_evaluated": False, "model_qualified": False,
                  "containers_created": 0, "license_declaration": "Apache-2.0",
                  "services_changed": False, "repo": REPO, "revision": REVISION,
                  "quantization": "Q4_K_M", "reserve_bytes": RESERVE,
                  "headroom_bytes": HEADROOM, "artifacts": []}
        try:
            for spec in specs:
                report["active_artifact"] = spec["name"]
                result = transfer(spec, destination, lambda: guard(base, destination))
                report["artifacts"].append({k: spec[k] for k in ("name", "size", "sha256")})
                print("PASS:", spec["name"], result, flush=True)
                guard(base, destination, remaining_bytes(destination, specs))
            guard(base, destination)
            report["free_bytes_after"] = shutil.disk_usage(destination).free
            report["passed"] = True
            print("All four exact shards verified. Runtime compatibility and task quality remain unqualified.", flush=True)
        except BaseException as error:
            # Never persist exception strings containing signed CDN URLs or credentials.
            report["error_type"] = type(error).__name__
            print("Acquisition stopped:", type(error).__name__, "— inspect retained partial sizes; no services changed", flush=True)
            raise SystemExit(1) from None
        finally:
            (work / "manifest.json").write_text(json.dumps(report, indent=2) + "\n")
            print("Manifest:", work / "manifest.json", flush=True)


if __name__ == "__main__":
    main()
