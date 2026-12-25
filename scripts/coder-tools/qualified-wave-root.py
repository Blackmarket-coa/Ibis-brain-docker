#!/usr/bin/python3 -I
"""Single-recipe root broker. No arbitrary command, user, unit, property or path.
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
ROOT=BASE/"model-lab-development-bb-fbm270"
STATE=Path("/var/lib/ibis-qualified-wave")
REQUEST="ibis-discovery-bf53f796142b03837faa7e211728ba4ff0adc1a14e79114a04f7731012b9cd54"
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

def read_json(p,uid):
    require(p.resolve()==p,"symlink in bound path")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        s=os.fstat(f.fileno())
        require(stat.S_ISREG(s.st_mode) and s.st_uid==uid and not s.st_mode&0o077,"unsafe bound file")
        raw=f.read(131073)
    require(len(raw)<=131072,"oversized binding")
    return json.loads(raw,object_pairs_hook=unique)

def wave_key(request,wave):
    require(request==REQUEST and type(wave) is dict and set(wave)=={"id","tasks","bindings","claimed"}
            and type(wave["id"]) is int and wave["id"] in (1,2) and wave["claimed"] is True,"unapproved wave")
    tasks=wave["tasks"];bindings=wave["bindings"]
    require(type(tasks) is list and tasks in (["A","B"],["A"],["B"])
            and (wave["id"]!=1 or tasks==["A","B"])
            and type(bindings) is dict and set(bindings)==set(tasks),"unapproved task set")
    for t in tasks:
        b=bindings[t]
        require(type(b) is dict and set(b)=={"attempt","lease"} and type(b["attempt"]) is int
                and b["attempt"]==wave["id"] and type(b["lease"]) is str
                and re.fullmatch(r"[0-9a-f]{64}",b["lease"]),"invalid lease")
    return hashlib.sha256(encode({"request":request,"wave":wave}).encode()).hexdigest()

def expected(key,base=BASE,root=ROOT):
    require(type(key) is str and re.fullmatch(r"[0-9a-f]{64}",key),"invalid key")
    job=root/"jobs"/key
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
    require(set(r)=={"action","key"} and r["action"] in ("launch","stop")
            and type(r["key"]) is str and re.fullmatch(r"[0-9a-f]{64}",r["key"]),"unknown broker operation")
    return r

def binding_ok(binding,key,unit,props,argv):
    require(type(binding) is dict and set(binding)=={"request","wave","manifest","unit","properties","argv"},
            "unexpected binding fields")
    require(wave_key(binding["request"],binding["wave"])==key and binding["unit"]==unit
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
    if r["action"]=="probe": print("qualified wave broker ready");return
    key=r["key"];control=ROOT/"controller"/key
    b=read_json(control/"launch.json",uid)
    unit,props,argv=expected(key)
    if r["action"]=="launch":
        binding_ok(b,key,unit,props,argv)
    else:
        # Directory inventory may change while a wave runs. Require the
        # original root-owned launch marker and exact invocation instead.
        require(wave_key(b["request"],b["wave"])==key and b["unit"]==unit
                and b["argv"]==argv,"stop binding mismatch")
    with (STATE/"lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        marker=STATE/("wave-"+str(b["wave"]["id"])+".json")
        closed=STATE/("invocation-"+str(b["wave"]["id"])+".json")
        if r["action"]=="launch":
            require(all((BASE/n/"PAUSED").is_file() for n in ("fbm-coder-19","owner-task-dispatch")),"legacy pause required")
            d=BASE/"development-discovery"
            require(not (d/"PAUSED").exists() and (d/"INTAKE_ENABLED").is_file(),"discovery paused")
            require(call(["/usr/sbin/getenforce"]).strip()=="Enforcing","SELinux must be enforcing")
            require(status(unit).get("LoadState")=="not-found","unit name occupied")
            require(not marker.exists(),"wave already attempted; reconcile instead")
            create_marker(marker,{"key":key,"unit":unit})
            flags=["--property="+k+"="+v for k,v in props.items()]
            flags += ["--property=RuntimeMaxSec=1500","--property=TimeoutStopSec=30",
                      "--property=UMask=0077","--property=SystemCallArchitectures=native"]
            # No user-defined command or property is passed to systemd.
            call([SYSTEMDRUN,"--no-block","--unit="+unit,*flags,*argv])
            # The root marker, exact unit identity, and durable controller
            # invocation must agree at stop. No relaunch on lost response.
            print("qualified wave submitted")
        else:
            require(read_json(marker,0)=={"key":key,"unit":unit},"unowned unit")
            st=status(unit)
            if st.get("LoadState")=="not-found": return
            inv=owned(st,unit,props,argv)
            require(read_json(control/"invocation.json",uid)=={"invocation":inv},"stop invocation mismatch")
            if not closed.exists(): create_marker(closed,{"invocation":inv})
            require(read_json(closed,0)=={"invocation":inv},"root invocation changed")
            call([SYSTEMCTL,"stop",unit])
            print("qualified wave stopped")

if __name__=="__main__":
    try: main()
    except Exception as e:
        print("broker refused: "+str(e),file=sys.stderr);sys.exit(1)
