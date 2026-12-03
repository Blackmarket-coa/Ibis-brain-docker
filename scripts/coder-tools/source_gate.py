"""Approved, version-bound source excerpts gated by a real secret scan."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import tempfile


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_bytes(root, relative):
    """Open every path component without following symlinks; bound source reads."""
    path = PurePosixPath(relative)
    if (not isinstance(relative, str) or path.is_absolute() or not path.parts
            or str(path) != relative or any(p in (".", "..") for p in path.parts)):
        raise ValueError("Invalid approved source path")
    descriptor = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for part in path.parts[:-1]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=descriptor)
            os.close(descriptor); descriptor = child
        file_descriptor = os.open(path.parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=descriptor)
        with os.fdopen(file_descriptor, "rb") as source:
            if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
                raise ValueError("Approved source is not a regular file")
            data = source.read(65537)
        if len(data) > 65536:
            raise ValueError("Approved source exceeds its byte budget")
        text = data.decode("utf-8")
        if "\x00" in text or any(len(line) > 2000 for line in text.splitlines()):
            raise ValueError("Approved source is not bounded text")
        return data
    finally:
        os.close(descriptor)


def read_scope(path):
    raw = Path(path).read_bytes()
    if len(raw) > 20000:
        raise ValueError("Source policy exceeds its budget")
    policy = json.loads(raw)
    if (not isinstance(policy, dict) or set(policy) != {"scope_id", "active", "kind", "encrypted", "revision", "files"}
            or policy["active"] is not True or policy["encrypted"] is not False or policy["kind"] != "source_code"
            or not isinstance(policy["scope_id"], str) or not re.fullmatch(r"[a-z0-9-]{1,80}", policy["scope_id"])
            or not isinstance(policy["revision"], str) or not re.fullmatch(r"[A-Za-z0-9._-]{1,80}", policy["revision"])
            or not isinstance(policy["files"], dict) or not 1 <= len(policy["files"]) <= 32):
        raise ValueError("Source policy denies access or has unknown classification")
    for name, digest in policy["files"].items():
        if (not isinstance(name, str) or not re.fullmatch(r"(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_.-]+", name)
                or any(p in (".", "..") for p in name.split("/"))
                or not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest)):
            raise ValueError("Invalid approved file manifest")
    return raw, policy


class SourceGate:
    def __init__(self, root, policy_file, cache_parent, tool_identity, scan, search):
        self.root, self.policy_file = Path(root), Path(policy_file)
        self.scan, self.search = scan, search
        self.cache = None
        self.receipt = None
        raw, policy = read_scope(self.policy_file)  # Permission check precedes source reads.
        self.policy_sha = sha(raw)
        self.policy = policy
        self.tool_identity = dict(tool_identity)
        try:
            sources = self.current()
            self.cache = Path(tempfile.mkdtemp(prefix="approved.", dir=cache_parent))
            for name, data in sources.items():
                target = self.cache / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
            outcome = self.scan(self.cache)
            if (not isinstance(outcome, dict) or type(outcome.get("exit_code")) is not int
                    or not isinstance(outcome.get("findings"), list)):
                raise ValueError("Invalid secret-scan result")
            if outcome["exit_code"] != 0 or outcome["findings"]:
                raise ValueError("Secret scan blocked source release")
            self.current()
            self.verify_copy()
            binding = {"scope_id": policy["scope_id"], "revision": policy["revision"],
                "policy_sha256": self.policy_sha, "files": policy["files"], "tools": self.tool_identity,
                "scan": outcome}
            self.receipt = {**binding, "binding_sha256": sha(json.dumps(binding, sort_keys=True, separators=(",", ":")).encode())}
        except Exception:
            self.close()
            raise

    def current(self):
        raw, policy = read_scope(self.policy_file)
        if sha(raw) != self.policy_sha:
            raise ValueError("Source permission or revision changed; prepare a fresh snapshot")
        result = {}
        for name, digest in policy["files"].items():
            data = file_bytes(self.root, name)
            if sha(data) != digest:
                raise ValueError("Source content changed; prepare a fresh snapshot")
            result[name] = data
        if sha(self.policy_file.read_bytes()) != self.policy_sha:
            raise ValueError("Source authority changed during snapshot validation")
        return result

    def verify_copy(self):
        if self.cache is None:
            raise ValueError("Approved snapshot was discarded")
        for name, expected in self.policy["files"].items():
            if sha(file_bytes(self.cache, name)) != expected:
                raise ValueError("Scanned snapshot changed")
        observed = {str(p.relative_to(self.cache)) for p in self.cache.rglob("*") if p.is_file() or p.is_symlink()}
        if observed != set(self.policy["files"]):
            raise ValueError("Unexpected file in the scanned snapshot")

    def retrieve(self, query):
        if not isinstance(query, str) or not 1 <= len(query) <= 80 or any(ord(c) < 32 for c in query):
            raise ValueError("Expected a bounded literal search")
        try:
            sources = self.current()
            self.verify_copy()
            result = self.search(self.cache, query, tuple(sorted(sources)))
            if result.get("exit_code") not in (0, 1) or not isinstance(result.get("matches"), list):
                raise ValueError("Search failed")
            matches = result["matches"]
            if (result["exit_code"] == 0) != bool(matches) or len(matches) > 96:
                raise ValueError("Search exit status and matches disagree")
            for match in matches:
                if (not isinstance(match, dict) or set(match) != {"path", "line", "text"}
                        or match["path"] not in sources or type(match["line"]) is not int or match["line"] < 1):
                    raise ValueError("Search returned an unapproved citation")
                lines = sources[match["path"]].decode().splitlines(keepends=True)
                if (match["line"] > len(lines) or match["text"] != lines[match["line"]-1]
                        or query not in match["text"]):
                    raise ValueError("Search excerpt differs from the approved source")
            self.current()
            self.verify_copy()
            return {"scope_id": self.policy["scope_id"], "revision": self.policy["revision"],
                    "policy_sha256": self.policy_sha, "binding_sha256": self.receipt["binding_sha256"],
                    "matches": sorted(matches, key=lambda m:(m["path"],m["line"]))[:3]}
        except Exception:
            self.close()
            raise

    def close(self):
        if self.cache is not None:
            shutil.rmtree(self.cache)
            self.cache = None
