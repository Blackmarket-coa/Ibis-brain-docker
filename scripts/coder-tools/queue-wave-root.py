#!/usr/bin/python3 -I
"""Catalog-bound root broker. No arbitrary command, user, unit, property or path.
Install root-owned; never import modules from the operator checkout.
"""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import pwd
import re
import stat
import subprocess
import sys

USER="blackmarket"
BASE=Path("/home/blackmarket/llm-benchmark.r4fQz399")
STATE=Path("/var/lib/ibis-development-queue-wave")
CATALOG=Path("/etc/ibis-development-queue/catalog.json")
REPO="Blackmarket-coa/free-black-market"
RUNTIME=("wave.py","review.py","stream_decoder.py")
HASH=r"[0-9a-f]{64}"
REQUEST=r"ibis-discovery-[0-9a-f]{64}"
ENGINE="/opt/ibis-runtime/llama.cpp/b12977/llama-server"
MODEL=str(BASE/"models/Qwen4-35B-A3B-Q8_0/Qwen4-35B-A3B-Q8_0-00001-of-00003.gguf")
SYSTEMCTL="/usr/bin/systemctl"
SYSTEMDRUN="/usr/bin/systemd-run"

def require(ok,msg):
    if not ok: raise ValueError(msg)

def unique(items):
    out={}
    for k,v in items:
        require(k not in out,"duplicate key");out[k]=v
    return out

def encode(v):
    return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True)

def safe_path(p):
    require(re.fullmatch(r"/[a-zA-Z0-9_./-]+",str(p)) and ".." not in p.parts,"unsafe path")
    return str(p)

def read_bytes(p,uid,maximum=131072,private=True):
    require(p.resolve()==p,"symlink in bound path")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        s=os.fstat(f.fileno())
        require(stat.S_ISREG(s.st_mode) and s.st_uid==uid and not s.st_mode&(0o077 if private else 0o022),"unsafe bound file")
        raw=f.read(maximum+1)
    require(len(raw)<=maximum,"oversized binding")
    return raw

def read_json(p,uid,maximum=131072,private=True):
    return json.loads(read_bytes(p,uid,maximum,private),object_pairs_hook=unique)

def catalog_value(c):
    require(type(c) is dict and set(c)=={"schema","runtime_pins","entries"} and type(c["schema"]) is int
            and c["schema"]==1,"catalog schema")
    pins=c["runtime_pins"];entries=c["entries"]
    require(type(pins) is dict and set(pins)==set(RUNTIME)
            and all(type(x) is str and re.fullmatch(HASH,x) for x in pins.values()),"catalog runtime pins")
    require(type(entries) is list and len(entries)<=32,"catalog size")
    seen=set()
    for e in entries:
        require(type(e) is dict and set(e)=={"issue","request","base_commit","pack_sha256","harness_sha256","tasks"}
                and type(e["issue"]) is int and 0<e["issue"]<2**31,"catalog entry")
        request="ibis-discovery-"+hashlib.sha256(encode([REPO,"issue",e["issue"]]).encode()).hexdigest()
        require(e["request"]==request and request not in seen
                and type(e["base_commit"]) is str and re.fullmatch(r"[0-9a-f]{40}",e["base_commit"])
                and all(type(e[k]) is str and re.fullmatch(HASH,e[k]) for k in ("pack_sha256","harness_sha256"))
                and e["tasks"] in (["A"],["A","B"]),"catalog entry identity")
        seen.add(request)
    return c

def catalog():
    require(CATALOG.parent.resolve()==CATALOG.parent and CATALOG.parent.stat().st_uid==0
            and not CATALOG.parent.stat().st_mode&0o022,"unsafe approval directory")
    return catalog_value(read_json(CATALOG,0,65536,False))

def root_for(request):
    require(type(request) is str and re.fullmatch(REQUEST,request),"invalid request")
    return BASE/("model-lab-development-queue-"+request.removeprefix("ibis-discovery-"))

def verify_files(root,uid,entry,pins,binding):
    require(root.resolve()==root and root.stat().st_uid==uid and not root.stat().st_mode&0o077,"private job root")
    require({p.name for p in (root/"bin").iterdir()}==set(RUNTIME),"unexpected runtime files")
    for n,h in pins.items():
        require(hashlib.sha256(read_bytes(root/"bin"/n,uid,2**20)).hexdigest()==h,"runtime pin changed")
    pack=read_bytes(root/"prepared/pack.json",uid,16*2**20)
    require(hashlib.sha256(pack).hexdigest()==entry["pack_sha256"],"approved pack changed")
    require(hashlib.sha256(read_bytes(root/"prepared/test.mjs",uid,2**20)).hexdigest()==entry["harness_sha256"],
            "approved harness changed")
    p=json.loads(pack,object_pairs_hook=unique)
    require(p["request"]==entry["request"] and p["base_commit"]==entry["base_commit"]
            and p["harness_sha256"]==entry["harness_sha256"] and [t["id"] for t in p["tasks"]]==entry["tasks"]
            and p["capacity"]==len(entry["tasks"]),"pack/approval binding")
    key=wave_key(entry["request"],binding["wave"],entry["tasks"])
    job=root/"jobs"/key
    require(read_json(job/"manifest.json",uid)==binding["manifest"],"manifest binding")
    for c in binding["manifest"]["cases"]:
        require(hashlib.sha256(read_bytes(job/("prompt-"+c["case"]+".txt"),uid,2**20)).hexdigest()==c["sha256"],
                "prompt changed")

def wave_key(request,wave,approved):
    require(type(request) is str and re.fullmatch(REQUEST,request) and type(wave) is dict and set(wave)=={"id","tasks","bindings","claimed"}
            and type(wave["id"]) is int and wave["id"] in (1,2) and wave["claimed"] is True,"unapproved wave")
    tasks=wave["tasks"];bindings=wave["bindings"]
    require(type(tasks) is list and tasks in (["A","B"],["A"],["B"])
            and set(tasks)<=set(approved) and (wave["id"]!=1 or tasks==approved)
            and type(bindings) is dict and set(bindings)==set(tasks),"unapproved task set")
    for t in tasks:
        b=bindings[t]
        require(type(b) is dict and set(b)=={"attempt","lease"} and type(b["attempt"]) is int
                and b["attempt"]==wave["id"] and type(b["lease"]) is str
                and re.fullmatch(r"[0-9a-f]{64}",b["lease"]),"invalid lease")
    return hashlib.sha256(encode({"request":request,"wave":wave}).encode()).hexdigest()

def expected(key,base,root, *, inventory=True):
    require(type(key) is str and re.fullmatch(r"[0-9a-f]{64}",key),"invalid key")
    job=root/"jobs"/key
    blocked=[]
    if inventory:
        blocked=[p for p in base.iterdir() if p!=root and p.name not in ("models","fbm-coder-19","owner-task-dispatch")]
        blocked += [p for p in root.iterdir() if p.name not in ("bin","jobs")]
        blocked += [p for p in (root/"jobs").iterdir() if p!=job]
        blocked += [p for n in ("fbm-coder-19","owner-task-dispatch") for p in (base/n).iterdir() if p.name not in ("PAUSED","worker.lock")]
    props={"Description":"Ibis staged development "+key,"User":USER,"PrivateNetwork":"yes",
           "PrivateTmp":"yes","ProtectSystem":"strict","ProtectHome":"read-only","NoNewPrivileges":"yes",
           "KillMode":"control-group","MemoryMax":str(192*2**30),"MemorySwapMax":"0","RemainAfterExit":"yes",
           "Restart":"no","TasksMax":"512","AllowedCPUs":"0-7 10-17","RestrictAddressFamilies":"AF_INET AF_INET6",
           "ReadWritePaths":safe_path(job),"InaccessiblePaths":" ".join(sorted(safe_path(p) for p in blocked)),
           "UnsetEnvironment":"PYTHONOPTIMIZE PYTHONPATH PYTHONHOME"}
    argv=["/usr/bin/python3","-B",safe_path(root/"bin/wave.py"),safe_path(root),safe_path(base),ENGINE,MODEL,safe_path(job)]
    return "ibis-development-"+key[:32]+".service",props,argv

def request_value(raw):
    require(len(raw)<=1024,"oversized request")
    r=json.loads(raw,object_pairs_hook=unique)
    require(type(r) is dict,"request object required")
    if r=={"action":"probe"}: return r
    require(set(r)=={"action","key","request"} and type(r["request"]) is str and re.fullmatch(REQUEST,r["request"]) and r["action"] in ("launch","stop")
            and type(r["key"]) is str and re.fullmatch(r"[0-9a-f]{64}",r["key"]),"unknown broker operation")
    return r

def binding_ok(binding,key,unit,props,argv,entry):
    require(type(binding) is dict and set(binding)=={"request","wave","manifest","unit","properties","argv"},
            "unexpected binding fields")
    require(binding["request"]==entry["request"] and wave_key(binding["request"],binding["wave"],entry["tasks"])==key and binding["unit"]==unit
            and binding["properties"]==props and binding["argv"]==argv,"binding outside approved recipe")
    m=binding["manifest"]
    require(type(m) is dict and set(m)=={"profile","wave","cases"}
            and m["profile"]=="parallel-socket-local-8-8" and m["wave"]==binding["wave"]["id"]
            and type(m["cases"]) is list and len(m["cases"])==len(binding["wave"]["tasks"]),"wrong wave manifest")
    for n,c in zip("AB",m["cases"]):
        require(type(c) is dict and set(c)=={"case","sha256"} and c["case"]==n
                and type(c["sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}",c["sha256"]),"wrong case binding")

def call(argv, missing=False):
    p=subprocess.run(argv,env={"PATH":"/usr/bin:/bin","LANG":"C"},stdin=subprocess.DEVNULL,
                     text=True,capture_output=True,timeout=35)
    require(p.returncode==0 or (missing and "LoadState=not-found" in p.stdout.splitlines()),"systemd operation failed")
    return p.stdout

def status(unit):
    out=call([SYSTEMCTL,"show",unit,"-p","LoadState","-p","User","-p","Description",
              "-p","ExecStart","-p","InvocationID","-p","Transient"],missing=True)
    return dict(x.split("=",1) for x in out.splitlines() if "=" in x)

def owned(status,unit,props,argv):
    inv=status.get("InvocationID","")
    require(status.get("LoadState")=="loaded" and status.get("User")==USER and status.get("Transient")=="yes"
            and status.get("Description")==props["Description"] and "argv[]="+" ".join(argv)+" ;" in status.get("ExecStart","")
            and re.fullmatch(r"[0-9a-f]{32}",inv) and inv!="0"*32,"unit identity mismatch")
    return inv

def create_marker(p,obj):
    with p.open("x") as f:
        json.dump(obj,f,sort_keys=True);f.flush();os.fsync(f.fileno())
    fd=os.open(p.parent,os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)

def main():
    os.umask(0o077)
    uid=pwd.getpwnam(USER).pw_uid
    require(os.geteuid()==0 and os.environ.get("SUDO_USER")==USER and os.environ.get("SUDO_UID")==str(uid)
            and len(sys.argv)==1,"approved operator only")
    r=request_value(sys.stdin.buffer.read(1025))
    require(STATE.resolve()==STATE and STATE.stat().st_uid==0 and STATE.stat().st_mode&0o077==0,"unsafe root state")
    if r["action"]=="probe":
        print("catalog wave broker ready; approved packs:",len(catalog()["entries"]));return
    key=r["key"];request=r["request"];root=root_for(request)
    control=root/"controller"/key
    with (STATE/"lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        active=STATE/"active.json"
        b=read_json(control/"launch.json",uid)
        require(b["request"]==request,"request binding mismatch")
        wave=b["wave"]["id"]
        require(type(wave) is int and wave in (1,2),"wave bound")
        marker=STATE/(request+"-wave-"+str(wave)+".json")
        closed=STATE/(request+"-invocation-"+str(wave)+".json")
        if r["action"]=="launch":
            c=catalog();matches=[e for e in c["entries"] if e["request"]==request]
            require(len(matches)==1,"request not approved")
            entry=matches[0]
            unit,props,argv=expected(key,BASE,root)
            binding_ok(b,key,unit,props,argv,entry)
            verify_files(root,uid,entry,c["runtime_pins"],b)
            require(all((BASE/n/"PAUSED").is_file() for n in ("fbm-coder-19","owner-task-dispatch")),"legacy pause required")
            d=BASE/"development-discovery"
            require(not (d/"PAUSED").exists() and (d/"INTAKE_ENABLED").is_file()
                    and not (BASE/"development-qualified-queue/PAUSED").exists(),"discovery or development paused")
            require(call(["/usr/sbin/getenforce"]).strip()=="Enforcing","SELinux must be enforcing")
            require(not call([SYSTEMCTL,"list-units","--all","--no-legend","--plain","--state=active,activating,deactivating,failed","ibis-development-*.service"]).strip(),
                    "another development unit needs reconciliation")
            require(status(unit).get("LoadState")=="not-found","unit name occupied")
            require(not active.exists() and not marker.exists(),"active or previously attempted wave; reconcile")
            if wave==2:
                require((STATE/(request+"-invocation-1.json")).is_file(),"first wave not closed")
            record={"key":key,"unit":unit,"request":request,"tasks":entry["tasks"]}
            create_marker(marker,record);create_marker(active,record)
            flags=["--property="+k+"="+v for k,v in props.items()]
            flags += ["--property=RuntimeMaxSec=1500","--property=TimeoutStopSec=30",
                      "--property=UMask=0077","--property=SystemCallArchitectures=native"]
            call([SYSTEMDRUN,"--no-block","--unit="+unit,*flags,*argv])
            print("catalog wave submitted")
        else:
            # Revoked catalog entries may still stop their own already-owned unit.
            record=read_json(marker,0)
            unit,props,argv=expected(key,BASE,root,inventory=False)
            require(record=={"key":key,"unit":unit,"request":request,"tasks":record["tasks"]}
                    and wave_key(request,b["wave"],record["tasks"])==key
                    and b["unit"]==unit and b["argv"]==argv,"stop binding mismatch")
            require(read_json(active,0)==record,"not the active owned wave")
            st=status(unit)
            if st.get("LoadState")!="not-found":
                inv=owned(st,unit,props,argv)
                require(read_json(control/"invocation.json",uid)=={"invocation":inv},"stop invocation mismatch")
                if not closed.exists():create_marker(closed,{"invocation":inv})
                require(read_json(closed,0)=={"invocation":inv},"root invocation changed")
                call([SYSTEMCTL,"stop",unit])
            else:
                require(closed.is_file() and read_json(closed,0)==read_json(control/"invocation.json",uid),
                        "unrecorded shutdown; reconcile")
            active.unlink()
            fd=os.open(STATE,os.O_DIRECTORY)
            try:os.fsync(fd)
            finally:os.close(fd)
            print("catalog wave stopped")

if __name__=="__main__":
    try: main()
    except Exception as e:
        print("broker refused: "+str(e),file=sys.stderr);sys.exit(1)
