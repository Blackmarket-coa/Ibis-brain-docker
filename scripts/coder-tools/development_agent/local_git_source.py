"""Owner-enrolled, server-local read-only Git authority for the BF worker."""
import hashlib
import json
import os
from pathlib import Path
import re
import selectors
import stat
import subprocess
import time

from .draft_publisher import REPO, MAX_FILE, MAX_REPLY, blob_sha
from .prepared import require

APPROVAL=Path("/etc/ibis-local-source.json")
REPOSITORY=Path("/var/lib/ibis-local-source/free-black-market.git")
SHA=re.compile(r"[0-9a-f]{40}")
MAX_ROWS=40000
MAX_APPROVAL=4096
GIT="/usr/bin/git"


def trusted(path,uid,directory=False):
    path=Path(path);s=path.lstat()
    require(path.resolve()==path and s.st_uid==uid and not s.st_mode&0o022
            and (stat.S_ISDIR(s.st_mode) if directory else stat.S_ISREG(s.st_mode)),
            "local Git authority must be owner-controlled regular storage")
    return s


def approval(path,uid):
    s=trusted(path,uid)
    require(s.st_size<=MAX_APPROVAL,"local Git approval size")
    data=json.loads(path.read_bytes())
    require(type(data) is dict and type(data.get("schema")) is int
            and data.get("repository")==REPO and type(data.get("head")) is str
            and SHA.fullmatch(data["head"]), "local Git approval schema")
    if data["schema"]==1:
        require(set(data)=={"schema","repository","head"},"local Git approval schema")
    elif data["schema"]==2:
        require(set(data)=={"schema","repository","head","public_head"}
                and type(data["public_head"]) is str and SHA.fullmatch(data["public_head"])
                and data["public_head"]!=data["head"],"private local Git approval schema")
    else:
        require(False,"local Git approval schema")
    return data


def object_sha(kind,raw):
    return hashlib.sha1(kind.encode()+b" "+str(len(raw)).encode()+b"\0"+raw).hexdigest()


class LocalGitSource:
    """No network, no writes, no worktree, no replace refs or implicit fallback.

    The root-owned enrollment pins the exact local main revision. Moving main
    requires explicit owner enrollment of the new head and fresh qualification.
    GitHub remains a separate issue/CI/publication transport.
    """
    def __init__(self,repo,record,check,uid=0):
        self.repo=Path(repo);self.record=record;self.check=check;self.uid=uid
        self.local_snapshot=None;self.snapshot_blob_hits=0;self.api_blob_requests=0
        self.local_git_reads=0;self.seen=set();self.allowed=None;self.tree_id=None
        self.private=record["schema"]==2
        self.excluded=set()
        trusted(self.repo.parent,uid,True);trusted(self.repo,uid,True)
        for name in ("HEAD","config"):trusted(self.repo/name,uid)
        for name in ("objects","refs"):trusted(self.repo/name,uid,True)
        for name in ("shallow","objects/info/alternates","objects/info/http-alternates",
                     "info/grafts","commondir","worktrees","refs/replace"):
            p=self.repo/name
            require(not p.exists() and not p.is_symlink(),"unsupported local Git layout")
        # No external object store, links, replace objects or writable Git
        # metadata below the explicitly owner-controlled bare repository.
        count=0
        def unreadable(exc):raise exc
        for directory,dirs,files in os.walk(self.repo,followlinks=False,onerror=unreadable):
            for name,isdir in [(x,True) for x in dirs]+[(x,False) for x in files]:
                count+=1;require(count<=100000,"local Git layout bound")
                path=Path(directory)/name
                s=trusted(path,uid,isdir)
                if not isdir:
                    require(s.st_nlink==1 and not name.endswith(".promisor"),
                            "local Git objects must be private and complete")
        require(self.run(["rev-parse","--is-bare-repository"],32)==b"true\n",
                "bare local Git repository required")
        require(self.run(["rev-parse","--show-object-format"],32)==b"sha1\n",
                "SHA-1 local Git repository required")
        self.ref("main")
        if self.private:
            # Owner pins an already-public ancestor, not an inferred or remote
            # revision. Exclude every path changed since it, including renames
            # and mode changes. Private commit history never leaves the server.
            public=record["public_head"]
            raw=self.run(["cat-file","commit",public],MAX_REPLY)
            require(object_sha("commit",raw)==public,"public baseline identity")
            require(self.run(["merge-base","--is-ancestor",public,record["head"]],32)==b"",
                    "public baseline must be an ancestor")
            raw=self.run(["diff-tree","--no-commit-id","--name-only","--no-renames",
                          "--no-ext-diff","--no-textconv","--ignore-submodules=none",
                          "-r","-z",public,record["head"],"--"],MAX_REPLY)
            require(not raw or raw.endswith(b"\0"),"complete private path comparison")
            paths=raw[:-1].split(b"\0") if raw else []
            require(len(paths)<=MAX_ROWS,"private path count")
            self.excluded={p.decode("utf-8") for p in paths}
            require(len(self.excluded)==len(paths),"ambiguous private path comparison")

    def inventory(self,tree):
        # The full tree receipt remains bound to the enrolled commit. Only
        # unchanged public regular files enter the scheduler/model inventory.
        require(tree["sha"]==self.tree_id and tree["truncated"] is False,
                "local inventory identity")
        return {r["path"]:r for r in tree["tree"] if r["type"]=="blob"
                and r["mode"]=="100644" and r["path"] not in self.excluded}

    def run(self,args,limit=MAX_REPLY):
        self.check()
        # Ignore ambient Git config and environment. Disable every protocol,
        # replacement refs and lazy fetching; no shell or arbitrary Git args.
        env={"PATH":"/usr/bin:/bin","HOME":"/nonexistent","LANG":"C",
             "GIT_CONFIG_NOSYSTEM":"1","GIT_CONFIG_GLOBAL":"/dev/null",
             "GIT_TERMINAL_PROMPT":"0","GIT_NO_LAZY_FETCH":"1","GIT_OPTIONAL_LOCKS":"0"}
        cmd=[GIT,"--no-replace-objects","-c","safe.directory="+str(self.repo),
             "-c","protocol.allow=never","-c","core.hooksPath=/dev/null",
             "--git-dir="+str(self.repo),*args]
        data=bytearray()
        with subprocess.Popen(cmd,env=env,cwd="/",stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE,stderr=subprocess.DEVNULL) as proc:
            try:
                with selectors.DefaultSelector() as selector:
                    selector.register(proc.stdout,selectors.EVENT_READ)
                    end=time.monotonic()+30
                    while True:
                        remaining=end-time.monotonic()
                        require(remaining>0 and selector.select(remaining),"local Git read deadline")
                        chunk=os.read(proc.stdout.fileno(),min(65536,limit+1-len(data)))
                        if not chunk:break
                        data.extend(chunk);require(len(data)<=limit,"local Git output bound")
                require(proc.wait(timeout=max(0.1,end-time.monotonic()))==0,"local Git read failed")
            finally:
                if proc.poll() is None:proc.kill();proc.wait()
        self.check()
        return bytes(data)

    def ref(self,branch):
        require(branch=="main","source branch scope")
        raw=self.run(["rev-parse","--verify","refs/heads/main"],64)
        head=raw.decode("ascii").strip()
        require(SHA.fullmatch(head) and head==self.record["head"],"local main changed or not owner-enrolled")
        return head

    def commit(self,sha):
        require(sha==self.ref("main"),"local commit outside enrolled head")
        raw=self.run(["cat-file","commit",sha],MAX_REPLY)
        require(object_sha("commit",raw)==sha,"local commit hash mismatch")
        match=re.match(rb"tree ([0-9a-f]{40})\n",raw)
        require(match is not None,"local commit tree identity")
        self.tree_id=match[1].decode("ascii")
        return {"sha":sha,"tree":{"sha":self.tree_id}}

    def tree(self,sha):
        require(type(sha) is str and sha==self.tree_id and SHA.fullmatch(sha),"local tree outside enrolled head")
        raw=self.run(["ls-tree","-r","-t","-l","-z",sha],MAX_REPLY)
        require(raw.endswith(b"\0"),"complete local tree required")
        rows=[];paths=set();allowed={}
        for record in raw[:-1].split(b"\0"):
            require(len(rows)<MAX_ROWS,"local tree row bound")
            meta,path=record.split(b"\t",1)
            mode,kind,obj,size=meta.decode("ascii").split()
            path=path.decode("utf-8")
            require(path and path not in paths and all(x not in ("",".","..") for x in path.split("/"))
                    and SHA.fullmatch(obj) and (mode,kind) in {
                    ("040000","tree"),("100644","blob"),("100755","blob"),
                    ("120000","blob"),("160000","commit")},"local tree entry")
            paths.add(path);row={"path":path,"mode":mode,"type":kind,"sha":obj}
            if kind=="blob":
                require(size.isdecimal(),"local blob size")
                n=int(size);row["size"]=n
                if mode=="100644" and 0<n<=MAX_FILE and path not in self.excluded:
                    require(obj not in allowed or allowed[obj]==n,"local blob size mismatch")
                    allowed[obj]=n
            else:require(size=="-","local non-blob size")
            rows.append(row)
        self.allowed=allowed
        return {"sha":sha,"truncated":False,"tree":rows}

    def blob(self,sha):
        require(type(sha) is str and self.allowed is not None and sha in self.allowed,
                "local blob outside enrolled regular-file inventory")
        size=self.allowed[sha]
        raw=self.run(["cat-file","blob",sha],size)
        require(len(raw)==size and blob_sha(raw)==sha,"local blob identity")
        self.local_git_reads+=1;self.seen.add(sha)
        return raw

    def cached_blob_ids(self):
        # Keep navigation bounded to previously observed objects, not the
        # entire local repository.
        return sorted(self.seen)

    def peek_blob(self,sha):
        return self.blob(sha) if sha in self.seen else None


def approved(path=APPROVAL,repo=REPOSITORY,uid=0):
    path=Path(path);repo=Path(repo)
    if not path.exists() and not path.is_symlink():return None
    record=approval(path,uid)
    def unchanged():
        require(approval(path,uid)==record,"local Git approval changed")
    return LocalGitSource(repo,record,unchanged,uid)


def verify():
    """Owner invokes as existing unprivileged worker, with worker drained."""
    import sys
    require(os.getuid()!=0 and sys.argv[1:]==["--verify"],"explicit non-root local source verification required")
    from .source_snapshot import selected
    from .scheduler import encode
    source=approved()
    require(source is not None,"local Git approval missing")
    head=source.ref("main");commit=source.commit(head);tree=source.tree(commit["tree"]["sha"])
    inventory=source.inventory(tree)
    paths=selected(inventory)
    # Check every object from the already qualified backend selection; no
    # network or test execution. The current tree hash binds the full source.
    for sha in sorted({r["sha"] for r in paths.values()}):source.blob(sha)
    require(source.ref("main")==head,"local source moved")
    print(encode({"stage":"BF","state":"local_git_source_ready","base_commit":head,
                  "tree":tree["sha"],"inventory_paths":len(inventory),
                  "source_visibility":"private_restricted" if source.private else "public",
                  "private_excluded_paths":len(source.excluded),
                  "verified_backend_paths":len(paths),"local_git_reads":source.local_git_reads,
                  "source_api_blob_requests":0,"verified_repairs":0,"github_writes":False,
                  "production_modified":False,"deployment_authorized":False}),flush=True)


if __name__=="__main__":
    verify()
