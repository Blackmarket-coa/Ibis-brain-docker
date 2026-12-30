"""Bound public source retrieval without adding credentials or write authority."""
import json
import os
from pathlib import Path
import re
import stat
import time

from .draft_publisher import blob_sha, MAX_FILE, MAX_REPLY
from .fedora import read, seal
from .scheduler import digest, encode

SHA=re.compile(r"[0-9a-f]{40}")


def require(ok,message):
    if not ok:raise RuntimeError(message)


class ReadThrottled(RuntimeError):
    def __init__(self,until,status):
        self.until,self.status=until,status
        super().__init__(f"GitHub public read throttled ({status}); retry after epoch {until}")


def bounded_int(value):
    if type(value) is str and re.fullmatch(r"[0-9]{1,18}",value):return int(value)
    return None


def github_read_error(response,label,now=None):
    status=response.status
    if status not in (403,429):return RuntimeError(f"{label}: {status}")
    remaining=response.getheader("X-RateLimit-Remaining")
    reset=bounded_int(response.getheader("X-RateLimit-Reset"))
    retry=bounded_int(response.getheader("Retry-After"))
    secondary=False
    if status==403 and remaining!="0" and retry is None:
        # Only classify an otherwise ambiguous 403 as throttling if GitHub
        # explicitly says so. Never relay remote response text into a prompt.
        message=response.read(4096).lower()
        secondary=b"secondary rate limit" in message or b"api rate limit exceeded" in message
        if not secondary:return RuntimeError(f"{label}: {status} (access denied; no throttle evidence)")
    t=int(time.time() if now is None else now)
    until=t+max(60,retry or 0)+1
    if remaining=="0" and reset is not None:until=max(until,reset+1)
    return ReadThrottled(until,status)


def private_file(path):
    s=path.lstat()
    require(stat.S_ISREG(s.st_mode) and s.st_uid==os.getuid() and s.st_mode&0o077==0,
            "unsafe source cache file")


class SourceCooldown:
    """Private mutable operational state, separate from immutable task evidence."""
    def __init__(self,path,now=time.time):
        self.path,self.now=Path(path),now
        self.until,self.status=0,429
        if self.path.exists() or self.path.is_symlink():
            private_file(self.path)
            obj=json.loads(read(self.path,4096))
            require(type(obj) is dict and set(obj)=={"until","status"} and
                    type(obj["until"]) is int and obj["until"]>=0 and obj["status"] in (403,429),"source cooldown state")
            self.until,self.status=obj["until"],obj["status"]

    def check(self):
        if self.now()<self.until:raise ReadThrottled(self.until,self.status)

    def call(self,fn,*args):
        self.check()
        try:return fn(*args)
        except ReadThrottled as exc:
            if exc.until>self.until:
                self.until,self.status=exc.until,exc.status
                tmp=self.path.with_name("."+self.path.name+"-"+os.urandom(8).hex())
                try:
                    seal(tmp,{"until":self.until,"status":self.status})
                    os.replace(tmp,self.path)
                    fd=os.open(self.path.parent,os.O_DIRECTORY)
                    try:os.fsync(fd)
                    finally:os.close(fd)
                finally:tmp.unlink(missing_ok=True)
            raise


class CachedSource:
    """Cache only immutable SHA-keyed source objects; refs are always live."""
    def __init__(self,upstream,root,cooldown,max_bytes=64*2**20,max_entries=1024):
        self.upstream,self.root,self.cooldown=upstream,Path(root),cooldown
        self.root.mkdir(mode=0o700,exist_ok=True)
        s=self.root.lstat()
        require(self.root.resolve()==self.root and stat.S_ISDIR(s.st_mode) and s.st_uid==os.getuid()
                and s.st_mode&0o077==0,"private owned source cache required")
        self.max_bytes,self.max_entries=max_bytes,max_entries
        self.local_snapshot=None
        self.snapshot_blob_hits=0;self.api_blob_requests=0
        files=list(self.root.iterdir())
        self.used_entries=len(files)
        self.used_bytes=sum(p.lstat().st_size for p in files)

    def _path(self,kind,sha):
        require(type(sha) is str and SHA.fullmatch(sha),"source object SHA")
        return self.root/(kind+"-"+sha)

    def _read(self,path,maximum):
        if not path.exists() and not path.is_symlink():return None
        private_file(path)
        return read(path,maximum)

    def _save(self,path,raw):
        if self.used_entries>=self.max_entries or self.used_bytes+len(raw)>self.max_bytes:return
        seal(path,raw)
        self.used_entries+=1;self.used_bytes+=len(raw)

    def ref(self,branch):
        require(branch=="main","source branch scope")
        value=self.cooldown.call(self.upstream.ref,branch)
        require(type(value) is str and SHA.fullmatch(value),"source head identity")
        return value

    def _json(self,kind,sha,fetch,validate):
        path=self._path(kind,sha)
        raw=self._read(path,MAX_REPLY+4096)
        if raw is not None:
            entry=json.loads(raw)
            require(type(entry) is dict and set(entry)=={"payload","sha256"} and
                    digest(encode(entry["payload"]).encode())==entry["sha256"],"source cache integrity")
            value=entry["payload"]
        else:value=self.cooldown.call(fetch,sha)
        validate(value)
        if raw is None:
            payload=encode(value).encode()
            if len(payload)<=MAX_REPLY:
                self._save(path,encode({"payload":value,"sha256":digest(payload)}).encode())
        return value

    def commit(self,sha):
        def validate(value):
            require(type(value) is dict and value.get("sha")==sha and type(value.get("tree")) is dict and
                    type(value["tree"].get("sha")) is str and SHA.fullmatch(value["tree"]["sha"]),"source commit identity")
        return self._json("commit",sha,self.upstream.commit,validate)

    def tree(self,sha):
        def validate(value):
            require(type(value) is dict and value.get("sha")==sha and value.get("truncated") is False and
                    type(value.get("tree")) is list,"complete source tree identity")
        return self._json("tree",sha,self.upstream.tree,validate)

    def blob(self,sha):
        path=self._path("blob",sha)
        raw=self._read(path,MAX_FILE)
        cached=raw is not None
        if not cached and self.local_snapshot is not None:
            raw=self.local_snapshot.blob(sha)
            if raw is not None:self.snapshot_blob_hits+=1
        if raw is None:
            self.cooldown.check()
            self.api_blob_requests+=1
            raw=self.cooldown.call(self.upstream.blob,sha)
        require(type(raw) is bytes and 0<len(raw)<=MAX_FILE and blob_sha(raw)==sha,"source blob identity")
        if not cached:self._save(path,raw)
        return raw

    def cached_blob_ids(self):
        """List immutable cache keys only; no remote request or payload read."""
        return sorted(p.name[5:] for p in self.root.iterdir() if p.name.startswith("blob-") and SHA.fullmatch(p.name[5:]))

    def peek_blob(self,sha):
        """A missing cache key remains missing; never contact GitHub."""
        raw=self._read(self._path("blob",sha),MAX_FILE)
        if raw is not None:require(0<len(raw)<=MAX_FILE and blob_sha(raw)==sha,"cached source blob identity")
        return raw
