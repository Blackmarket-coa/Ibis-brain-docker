"""CODER-45: real pinned search/secret tools with versioned source release checks."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess as sp
import tempfile

import install_foundation as foundation
import qualify_model_tools as isolation
from source_gate import SourceGate, sha

CANARY = "BMC_TEST_SECRET_" + "a73e5c94b281f069d85a3e72"
SCANNER_CONFIG = "[extend]\nuseDefault = true\n\n[[rules]]\nid = 'bmc-synthetic-canary'\ndescription = 'Synthetic fixture only'\nregex = '''BMC_TEST_SECRET_[a-f0-9]{24}'''\nkeywords = ['BMC_TEST_SECRET_']\n"


def scanner_result(code, report, stdout, stderr):
    if CANARY.encode() in stdout + stderr + report:
        raise ValueError("Secret scanner output was not redacted")
    findings = json.loads(report)
    if not isinstance(findings, list) or len(findings) > 100:
        raise ValueError("Invalid secret scanner report")
    safe = []
    for item in findings:
        if item.get("Secret") != "REDACTED" or item.get("Match") != "REDACTED":
            raise ValueError("Secret scanner finding was not fully redacted")
        safe.append({k: item[k] for k in ("RuleID", "File", "StartLine")})
    return {"exit_code": code, "findings": safe, "stdout_sha256": sha(stdout),
            "stderr_sha256": sha(stderr), "redaction_checked": True}


def search_result(code, stdout):
    if len(stdout) > 512*1024:
        raise ValueError("Search output exceeded its budget")
    matches = []
    for line in stdout.decode().splitlines():
        entry = json.loads(line)
        if entry.get("type") != "match":
            continue
        data = entry["data"]
        path = data["path"]["text"]
        if not path.startswith("/snapshot/"):
            raise ValueError("Search returned an unknown root")
        matches.append({"path": path[len("/snapshot/"):], "line": data["line_number"], "text": data["lines"]["text"]})
    return {"exit_code": code, "matches": matches}


class Tools:
    def __init__(self, execute, artifacts):
        self.execute, self.artifacts = execute, Path(artifacts)
        self.scans, self.searches = 0, 0

    def scan(self, snapshot):
        self.scans += 1
        directory = self.artifacts / f"scan-{self.scans}"
        directory.mkdir()
        try:
            code, stdout, stderr = self.execute("gitleaks", ["dir", "/snapshot", "--config", "/scan-policy.toml",
                "--redact=100", "--ignore-gitleaks-allow", "--no-banner", "--no-color", "--report-format=json",
                "--report-path=/results/report.json"], snapshot, directory)
            result = scanner_result(code, (directory / "report.json").read_bytes(), stdout, stderr)
            (directory / "sanitized.json").write_text(json.dumps(result, indent=2))
            return result
        finally:
            (directory / "report.json").unlink(missing_ok=True)

    def search(self, snapshot, query, files):
        self.searches += 1
        directory = self.artifacts / f"search-{self.searches}"
        directory.mkdir()
        code, stdout, stderr = self.execute("rg", ["--json", "--fixed-strings", "--line-number", "--max-count", "3",
            "--", query, *("/snapshot/"+name for name in files)], snapshot, directory)
        if CANARY.encode() in stdout + stderr:
            raise ValueError("Blocked material reached retrieval output")
        result = search_result(code, stdout)
        (directory / "status.json").write_text(json.dumps({"exit_code":code, "stdout_sha256":sha(stdout),
            "stderr_sha256":sha(stderr), "match_count":len(result["matches"])}))
        return result


class Containers:
    def __init__(self, base, work, tool_directory, *, timeout_seconds=2700):
        self.session = isolation.Session(base, work, owner="coder-source-gate-45", timeout_seconds=timeout_seconds)
        self.work, self.tools, self.counter = work, tool_directory, 0
        self.config = work / "scan-policy.toml"
        self.config.write_text(SCANNER_CONFIG)

    def execute(self, binary, args, snapshot, output):
        self.counter += 1
        mounts = {"/snapshot":(str(snapshot),False), "/tools":(str(self.tools),False),
                  "/results":(str(output),True), "/scan-policy.toml":(str(self.config),False)}
        options = ["--entrypoint", "/tools/"+binary]
        for destination,(source,writable) in mounts.items():
            options += ["--mount", f"type=bind,src={source},dst={destination}" + ("" if writable else ",readonly")]
        identifier = self.session.create(f"tool-{self.counter}", foundation.NODE, options, args, mounts=mounts)
        process = None
        try:
            process = sp.Popen(["docker","start","--attach",identifier],stdout=sp.PIPE,stderr=sp.PIPE)
            stdout,stderr = process.communicate(timeout=60)
            self.session.guard()
            exit_code=int(isolation.docker("wait",identifier).strip())
            state = json.loads(isolation.docker("inspect",identifier))[0]["State"]
            if state["Running"] or state.get("OOMKilled") or process.returncode not in (0,1) or state["ExitCode"]!=exit_code:
                raise ValueError("Source tool execution did not finish consistently")
            code=state["ExitCode"]
            if code not in (0,1):
                raise ValueError("Source tool execution failed")
            isolation.docker("rm",identifier)
            self.session.owned.remove(identifier)
            return code,stdout,stderr
        finally:
            if process is not None and process.poll() is None:
                process.kill();process.wait(timeout=10)


def foundation_tools(base, work):
    root=(base/"coder-tools").resolve()
    prior=Path((root/"foundation-current.txt").read_text().strip()).resolve(strict=True)
    if not prior.is_relative_to(root):
        raise ValueError("Foundation pointer is outside the tools directory")
    manifest=json.loads((prior/"manifest.json").read_text())
    if manifest.get("stage")!="tool-foundation" or manifest.get("assets")!=foundation.ASSETS:
        raise ValueError("Unexpected pinned tool foundation")
    directory=work/"tools";directory.mkdir()
    identity={}
    for name,spec in foundation.ASSETS.items():
        relative="bin/"+spec["binary"]
        source=prior/relative
        if source.is_symlink():
            raise ValueError("Tool binary was replaced by a symlink")
        data=source.read_bytes()
        if sha(data)!=manifest["files"].get(relative):
            raise ValueError("Tool binary changed since qualification")
        target=directory/spec["binary"];target.write_bytes(data);target.chmod(0o500)
        identity[name]={"version":spec["version"],"sha256":sha(data)}
    isolation.docker("image","inspect",foundation.NODE)
    return directory,identity


def exercise(work, tools, identity):
    root=work/"source";root.mkdir()
    (root/"src").mkdir()
    selected=root/"src/pricing.py"
    selected.write_text("def shipping_fee(quantity):\n    return quantity * 3\n")
    (root/"excluded.txt").write_text("SYNTHETIC_PROTECTED_CONTENT_SENTINEL\n")
    policy_file=work/"scope.json"
    policy={"scope_id":"bmc-synthetic-source","active":True,"kind":"source_code","encrypted":False,
            "revision":"synthetic-r1","files":{"src/pricing.py":sha(selected.read_bytes())}}
    def save(): policy_file.write_text(json.dumps(policy,sort_keys=True))
    def gate(): return SourceGate(root,policy_file,work,identity,tools.scan,tools.search)
    save()
    results=[]
    first=gate()
    try:
        packet=first.retrieve("shipping_fee")
        assert packet["revision"]=="synthetic-r1" and packet["matches"]==[
            {"path":"src/pricing.py","line":1,"text":"def shipping_fee(quantity):\n"}]
        assert first.retrieve("nonexistent_name")["matches"]==[]
        assert tools.scans==1
        (work/"clean-context.json").write_text(json.dumps(packet,indent=2))
        (work/"clean-scan-receipt.json").write_text(json.dumps(first.receipt,indent=2))
        results.append("clean context is cited; exact scan reused; missing query is empty")
        original=selected.read_bytes()
        selected.write_bytes(original.replace(b"* 3",b"* 4"))
        searches=tools.searches
        try: first.retrieve("shipping_fee")
        except ValueError: pass
        else: raise AssertionError("Changed source was released")
        assert first.cache is None and tools.searches==searches
        results.append("changed source rejected before search; cached copy discarded")
        policy["revision"]="synthetic-r2";policy["files"]={"src/pricing.py":sha(selected.read_bytes())};save()
        second=gate()
        try:
            assert second.retrieve("quantity * 4")["revision"]=="synthetic-r2"
            policy["active"]=False;save();searches=tools.searches
            try: second.retrieve("shipping_fee")
            except ValueError: pass
            else: raise AssertionError("Withdrawn source was released")
            assert second.cache is None and tools.searches==searches
            results.append("new revision rescanned; withdrawal rejects and discards cached copy")
        finally: second.close()
        policy["active"]=True;save()
        third=gate()
        policy["encrypted"]=True;save();searches=tools.searches
        try: third.retrieve("shipping_fee")
        except ValueError: pass
        else: raise AssertionError("Reclassified source was released")
        assert third.cache is None and tools.searches==searches
        results.append("protected reclassification rejects and discards cached copy")
        for classification in (True,None):
            policy["encrypted"]=classification;save();scans=tools.scans
            try: gate()
            except ValueError: pass
            else: raise AssertionError("Protected/unknown source was scanned")
            assert tools.scans==scans
        results.append("protected and unknown classifications rejected before scanning")
        policy["encrypted"]=False;save()
        content=selected.read_bytes();selected.unlink();selected.symlink_to(root/"excluded.txt");scans=tools.scans
        try: gate()
        except (ValueError,OSError): pass
        else: raise AssertionError("Symlink was accepted")
        assert tools.scans==scans
        selected.unlink();selected.write_bytes(content)
        results.append("symlink rejected before scanning excluded content")
        selected.write_text("fixture_token = '"+CANARY+"'  # gitleaks:allow\n")
        policy["revision"]="synthetic-secret";policy["files"]={"src/pricing.py":sha(selected.read_bytes())};save()
        searches=tools.searches
        try: gate()
        except ValueError as error:
            assert "Secret scan blocked" in str(error)
        else: raise AssertionError("Seeded secret was released")
        assert tools.searches==searches and not list(work.glob("approved.*"))
        results.append("real secret finding blocks retrieval; no secret-bearing cache remains")
    finally: first.close()
    for path in (work/"artifacts").rglob("*"):
        if path.is_file():
            assert CANARY.encode() not in path.read_bytes()
            assert b"SYNTHETIC_PROTECTED_CONTENT_SENTINEL" not in path.read_bytes()
    assert b"SYNTHETIC_PROTECTED_CONTENT_SENTINEL" not in (work/"clean-context.json").read_bytes()
    results.append("secret and excluded sentinels absent from emitted context and tool artifacts")
    return results


def main():
    os.umask(0o077)
    parser=argparse.ArgumentParser();parser.add_argument("--base",type=Path,required=True)
    base=parser.parse_args().base.resolve(strict=True);foundation.guard(base)
    with (base/"coder-tools/source-gate.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        work=Path(tempfile.mkdtemp(prefix="source-gate.",dir=base/"coder-tools"))
        print("=== CODER-45: source-version and secret-gate qualification ===",flush=True)
        print("Evidence:",work,flush=True)
        harness=work/"harness";harness.mkdir()
        for name in ("source_gate.py","qualify_source_gate.py","test_source_gate.py"):
            (harness/name).write_bytes(Path(__file__).with_name(name).read_bytes())
        directory,identity=foundation_tools(base,work)
        artifacts=work/"artifacts";artifacts.mkdir()
        containers=Containers(base,work,directory)
        tools=Tools(containers.execute,artifacts)
        try:
            results=exercise(work,tools,identity)
        finally:
            containers.session.close()
        foundation.guard(base)
        for result in results: print("PASS:",result,flush=True)
        manifest={"stage":"source-secret-gate-fixtures","tools":identity,"results":results,
                  "models_evaluated":False,"worker_connected":False,"automatic_coding_enabled":False,
                  "limits":"Synthetic pre-model source gate only; no dependency/static scan or full pipeline claim",
                  "files":{str(p.relative_to(work)):sha(p.read_bytes()) for p in work.rglob("*")
                           if p.is_file() and not p.is_symlink() and not p.is_relative_to(work/"source")}}
        (work/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
        print("=== CODER-45 PASS: versioned source release and real secret gate verified ===",flush=True)
        print("Manifest:",work/"manifest.json",flush=True)
        print("Coding remains paused. No model, real repository, task ledger or production service was changed.")


if __name__=="__main__":
    def stopped(signum,frame): raise InterruptedError("Owner stopped source-gate qualification")
    signal.signal(signal.SIGTERM,stopped)
    main()
