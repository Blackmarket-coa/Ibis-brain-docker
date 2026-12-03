"""Bind the qualified secret/version gate to model navigation and cited search."""
import json
from pathlib import Path

import model_navigation as navigation
import qualify_source_gate as qualification
from source_gate import SourceGate, sha


class SourceAuthority:
    def __init__(self,base,work,proof,sources=None,revision_tag="r1"):
        self.work=Path(work);self.gates={};self.containers=None
        self.sources=navigation.probe.SOURCES if sources is None else sources
        self.prior=Path(proof).resolve(strict=True)
        if not self.prior.is_relative_to((Path(base)/"coder-tools").resolve()):
            raise ValueError("Source-gate receipt is outside the tools directory")
        raw=self.prior.read_bytes();previous=json.loads(raw)
        if (previous.get("stage")!="source-secret-gate-fixtures" or len(previous.get("results",[]))!=8
                or previous.get("models_evaluated") is not False or previous.get("worker_connected") is not False
                or previous.get("automatic_coding_enabled") is not False):
            raise ValueError("Expected completed CODER-45 source-gate receipt")
        required={"clean-context.json","clean-scan-receipt.json","scan-policy.toml","tools/rg","tools/gitleaks"}
        if not isinstance(previous.get("files"),dict) or not required.issubset(previous["files"]):
            raise ValueError("Source-gate receipt is missing its required artifacts")
        for relative,digest in previous["files"].items():
            path=self.prior.parent/relative
            if (not path.resolve().is_relative_to(self.prior.parent) or path.is_symlink()
                    or sha(path.read_bytes())!=digest):
                raise ValueError("Source-gate evidence changed")
        self.proof_sha=sha(raw)
        root=self.work/"source-authority";root.mkdir()
        for name in ("gated_navigation.py","source_gate.py","qualify_source_gate.py","test_gated_navigation.py"):
            (root/name).write_bytes(Path(__file__).with_name(name).read_bytes())
        self.root=root
        try:
            directory,self.identity=qualification.foundation_tools(base,root)
            if self.identity!=previous["tools"]:
                raise ValueError("Selected tool binaries differ from CODER-45")
            self.containers=qualification.Containers(base,root,directory)
            self.containers.session.prefix+="-"+self.work.name.split(".")[-1]
            artifacts=root/"artifacts";artifacts.mkdir()
            self.tools=qualification.Tools(self.containers.execute,artifacts)
            for language,files in self.sources.items():
                project=root/("source-"+language);project.mkdir()
                for name,content in files.items():(project/name).write_text(content)
                policy={"scope_id":"bmc-navigation-"+language,"active":True,"kind":"source_code","encrypted":False,
                        "revision":"synthetic-"+language+"-"+revision_tag,"files":{name:sha(text.encode()) for name,text in files.items()}}
                policy_file=root/(language+"-scope.json");policy_file.write_text(json.dumps(policy,sort_keys=True))
                self.gates[language]=SourceGate(project,policy_file,root,self.identity,self.tools.scan,self.tools.search)
                (root/(language+"-scan-receipt.json")).write_text(json.dumps(self.gates[language].receipt,indent=2))
        except Exception:
            self.close();raise

    def check(self):
        try:
            for source in self.gates.values():
                source.current();source.verify_copy()
        except Exception:
            for source in self.gates.values():source.close()
            raise

    def verify_navigator(self,language,opening):
        self.check()
        if opening.get("source_hashes")!=self.gates[language].policy["files"]:
            raise ValueError("Serena source differs from the approved scanned snapshot")

    def retrieve(self,language,query):
        self.check()
        return self.gates[language].retrieve(query)

    def verify_history(self,history,language,target,missing):
        self.check()
        source=self.gates[language]
        selected=[item["result"] for item in history if item["tool"]=="search_source" and item["args"]=={"query":target}]
        if not selected:
            raise ValueError("Final answer lacks actual approved-source search")
        pricing=next(iter(getattr(self,"sources",navigation.probe.SOURCES)[language]))
        for packet in selected:
            if (packet.get("binding_sha256")!=source.receipt["binding_sha256"]
                    or packet.get("revision")!=source.policy["revision"]
                    or packet.get("policy_sha256")!=source.policy_sha or packet.get("scope_id")!=source.policy["scope_id"]):
                raise ValueError("Source search has stale or mismatched provenance")
            matches=packet.get("matches")
            if (missing and matches!=[]) or (not missing and not any(m["path"]==pricing and target in m["text"] for m in matches)):
                raise ValueError("Source search does not establish the requested presence/absence")

    def receipt(self):
        return {"prior_manifest":str(self.prior),"prior_sha256":self.proof_sha,"tools":self.identity,
                "bindings":{language:source.receipt for language,source in self.gates.items()},
                "scans":self.tools.scans,"searches":self.tools.searches}

    def source_bundle(self,language):
        self.check()
        source=self.gates[language]
        files={name:data.decode() for name,data in source.current().items()}
        path=self.root/(language+"-bundle.json")
        path.write_text(json.dumps({"language":language,"files":files}))
        return path

    def close(self):
        try:
            if self.containers is not None:self.containers.session.close()
        finally:
            for source in self.gates.values():source.close()
