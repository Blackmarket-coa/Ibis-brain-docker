"""Client of the narrow, independently installed root wave broker."""
import json
import re
import subprocess
from pathlib import Path
from development_agent.fedora import command, require

BROKER="/usr/local/libexec/ibis-qualified-wave"

def broker_run(root, *, delegate=command, invoke=None, broker=BROKER, request=None):
    root=Path(root)
    def send(action, key=None):
        payload={"action":action}
        if key is not None:
            if request is not None:
                require(re.fullmatch(r"ibis-discovery-[a-f0-9]{64}",request),"invalid request scope")
                payload["request"]=request
            require(re.fullmatch(r"[a-f0-9]{64}",key),"invalid wave key")
            payload["key"]=key
        if invoke is not None:
            return invoke(payload)
        p=subprocess.run(["/usr/bin/sudo","-n",broker],input=json.dumps(payload),text=True,
                         capture_output=True,timeout=45)
        require(p.returncode==0,"qualified wave broker rejected: "+p.stderr[-500:])
        return p.stdout
    def run(args):
        if args==["qualified-probe"]:
            return send("probe")
        if args[:3]==["sudo","-n","systemd-run"]:
            key=Path(args[-1]).name
            require(Path(args[-1])==root/"jobs"/key,"qualified job path")
            return send("launch",key)
        if args[:4]==["sudo","-n","systemctl","stop"] and len(args)==5:
            m=re.fullmatch(r"ibis-development-([a-f0-9]{32})\.service",args[4])
            require(m,"only an owned development unit may be stopped")
            keys=[p.name for p in (root/"controller").iterdir() if p.name.startswith(m[1]) and re.fullmatch(r"[a-f0-9]{64}",p.name)]
            require(len(keys)==1,"unique wave key required")
            return send("stop",keys[0])
        require(not args or Path(args[0]).name!="sudo","unexpected privileged operation")
        return delegate(args)
    return run
