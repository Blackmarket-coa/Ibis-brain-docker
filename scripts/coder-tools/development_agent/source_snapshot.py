"""Owner-prepared, exact-commit local backend source bytes.

Bulk transport is explicit, read-only and never attempted during a GitHub
cooldown. A snapshot is an optimization, not branch or execution authority.
No archive member is extracted to its supplied path or executed.
"""
import gzip
import hashlib
import http.client
import os
from pathlib import Path
import re
import stat
import tarfile
import time

from . import backend_jest as jest, backend_jest_lock as lock
from .draft_publisher import REPO, MAX_FILE, blob_sha
from .fedora import load, read, seal
from .prepared import require
from .source_reads import SHA, github_read_error, private_file

DIRECTORY="source-snapshots-v1"
SCHEMA=1
MAX_OBJECTS=4096
MAX_BYTES=32*2**20
MAX_COMPRESSED=128*2**20
MAX_EXPANDED=512*2**20
MAX_MEMBERS=40000
MAX_SNAPSHOTS=2
ARCHIVE_TIMEOUT=180
HEX=re.compile(r"[0-9a-f]{64}")


def directory(path):
    s=path.lstat()
    require(path.resolve()==path and stat.S_ISDIR(s.st_mode) and s.st_uid==os.getuid()
            and s.st_mode&0o077==0,"private owned source snapshot directory")
    return path


def location(state,head,tree):
    require(type(head) is str and SHA.fullmatch(head) and type(tree) is str and SHA.fullmatch(tree),
            "source snapshot pin")
    return state/DIRECTORY/(head+"-"+tree)


def selected(inventory):
    # Cover the existing backend closure allowlist, exact related tests and
    # runner inputs only. No production assets, secrets, or broader test scope.
    paths={p for p,row in inventory.items() if jest.source_ok(p,row)}
    paths.update(test for _,test in jest.candidates(inventory))
    paths.update(lock.PROJECT+"/"+name for name in lock.SOURCE_FILES)
    out={}
    for path in sorted(paths):
        row=inventory[path]
        require(row.get("path")==path and row.get("type")=="blob" and row.get("mode")=="100644"
                and type(row.get("size")) is int and 0<row["size"]<=MAX_FILE
                and type(row.get("sha")) is str and SHA.fullmatch(row["sha"]),"source snapshot row")
        out[path]={"sha":row["sha"],"size":row["size"]}
    require(0<len(out)<=MAX_OBJECTS and sum(row["size"] for row in out.values())<=MAX_BYTES,
            "source snapshot selection quota")
    return out


def objects_for(paths):
    result={}
    for row in paths.values():
        sha,size=row["sha"],row["size"]
        require(sha not in result or result[sha]==size,"source snapshot blob size conflict")
        result[sha]=size
    return result


class Snapshot:
    def __init__(self,root,head,tree,inventory):
        self.root=directory(root)
        directory(root.parent);directory(root/"objects")
        private_file(root/"manifest.json")
        m=load(root/"manifest.json")
        expected=selected(inventory);objects=objects_for(expected)
        require(type(m) is dict and set(m)=={"schema","repository","head","tree","paths","objects","bytes",
                "archive_sha256","archive_bytes"} and m["schema"]==SCHEMA and m["repository"]==REPO
                and m["head"]==head and m["tree"]==tree and m["paths"]==len(expected)
                and m["objects"]==objects and m["bytes"]==sum(objects.values())
                and type(m["archive_sha256"]) is str and HEX.fullmatch(m["archive_sha256"])
                and type(m["archive_bytes"]) is int and 0<m["archive_bytes"]<=MAX_COMPRESSED,
                "source snapshot manifest identity")
        require({p.name for p in (root/"objects").iterdir()}==set(objects),"source snapshot object inventory")
        self.manifest=m;self.objects=objects

    def blob(self,sha):
        require(type(sha) is str and SHA.fullmatch(sha),"source snapshot blob SHA")
        if sha not in self.objects:return None
        path=self.root/"objects"/sha
        directory(self.root);directory(path.parent);private_file(path)
        raw=read(path,MAX_FILE)
        require(len(raw)==self.objects[sha] and blob_sha(raw)==sha,"source snapshot blob identity")
        return raw

    def verify_all(self):
        for sha in self.objects:self.blob(sha)


def open_snapshot(state,head,tree,inventory):
    root=location(state,head,tree)
    if not root.exists() and not root.is_symlink():return None
    return Snapshot(root,head,tree,inventory)


def download(head,path,guard,*,connect=http.client.HTTPSConnection):
    """One exact public codeload request, no redirect/credentials/retry."""
    require(type(head) is str and SHA.fullmatch(head),"source snapshot archive head")
    deadline=time.monotonic()+ARCHIVE_TIMEOUT
    conn=connect("codeload.github.com",timeout=30)
    try:
        conn.request("GET","/"+REPO+"/tar.gz/"+head,
                     headers={"User-Agent":"ibis-private-source-snapshot","Accept":"application/gzip"})
        response=conn.getresponse()
        if response.status!=200:raise github_read_error(response,"source snapshot archive retrieval")
        length=response.getheader("Content-Length")
        if length is not None:
            require(length.isdecimal() and 0<int(length)<=MAX_COMPRESSED,"source snapshot archive size")
        count=0;h=hashlib.sha256()
        with path.open("xb") as f:
            os.fchmod(f.fileno(),0o600)
            while True:
                require(time.monotonic()<deadline,"source snapshot archive deadline")
                chunk=response.read(min(2**20,MAX_COMPRESSED-count+1))
                if not chunk:break
                count+=len(chunk);require(count<=MAX_COMPRESSED,"source snapshot archive quota")
                h.update(chunk);f.write(chunk)
                if count%(8*2**20)<len(chunk):guard()
            require(count>0 and (length is None or count==int(length)),"source snapshot archive incomplete")
            f.flush();os.fsync(f.fileno())
        guard()
        return h.hexdigest(),count
    finally:
        conn.close()


class Limited:
    def __init__(self,stream,limit):
        self.stream,self.left=stream,limit

    def read(self,n):
        require(type(n) is int and 0<=n<=self.left+1,"source snapshot expanded quota")
        data=self.stream.read(n)
        self.left-=len(data)
        require(self.left>=0,"source snapshot expanded quota")
        return data


def ingest(archive,root,head,tree,inventory,archive_info,guard=lambda:None):
    """Read bounded tar members as bytes, never extract archive paths."""
    paths=selected(inventory);objects=objects_for(paths)
    private_file(archive);h=hashlib.sha256();size=0
    with archive.open("rb") as f:
        while chunk:=f.read(2**20):
            size+=len(chunk);require(size<=MAX_COMPRESSED,"source snapshot archive quota");h.update(chunk)
    require((h.hexdigest(),size)==archive_info,"source snapshot archive input changed")
    directory(root);dest=root/"objects";dest.mkdir(mode=0o700)
    prefix=REPO.split("/")[1]+"-"+head
    seen=set();saved=set();count=0
    with gzip.open(archive,"rb") as gz:
        stream=Limited(gz,MAX_EXPANDED)
        with tarfile.open(fileobj=stream,mode="r|") as tar:
            for member in tar:
                count+=1;require(count<=MAX_MEMBERS,"source snapshot member quota")
                name=member.name.rstrip("/") if member.isdir() else member.name
                parts=name.split("/")
                require(parts[0]==prefix and all(p not in ("",".","..") for p in parts)
                        and "\x00" not in name,"source snapshot archive path")
                rel="/".join(parts[1:])
                if count%256==0:guard()
                if rel not in paths:continue
                want=paths[rel]
                require(rel not in seen and member.isreg() and not member.issparse()
                        and member.size==want["size"],"source snapshot archive member identity")
                reader=tar.extractfile(member)
                require(reader is not None,"source snapshot missing member")
                raw=reader.read(want["size"]+1)
                require(len(raw)==want["size"] and blob_sha(raw)==want["sha"],"source snapshot archive blob identity")
                seen.add(rel)
                if want["sha"] not in saved:
                    seal(dest/want["sha"],raw);saved.add(want["sha"])
        # Bound and fully consume the remaining gzip payload and validate its CRC.
        while stream.read(min(2**20,stream.left+1)):pass
    require(seen==set(paths) and saved==set(objects),"source snapshot incomplete selected archive")
    archive_sha,archive_bytes=archive_info
    manifest={"schema":SCHEMA,"repository":REPO,"head":head,"tree":tree,
              "paths":len(paths),"objects":objects,"bytes":sum(objects.values()),
              "archive_sha256":archive_sha,"archive_bytes":archive_bytes}
    seal(root/"manifest.json",manifest)
    result=Snapshot(root,head,tree,inventory);result.verify_all();guard()
    return result
