"""Combined staged workflow tests; mock remote and systemd, actual ledger/grader."""
import base64
import copy
import json
from pathlib import Path
import unittest

import test_development_agent as owner_fixtures
import test_draft_publisher as github_fixtures
import test_fedora_development as fedora_fixtures
from development_agent.draft_publisher import REPO, blob_sha, source_path
from development_agent.fedora import seal
from development_agent.isolated_checks import NodeImageChecks
from development_agent.prepared import PreparedWork, parse_choice
from development_agent.scheduler import digest, encode
from development_agent.staged import StagedDevelopment, verify_source


PATHS = {"A":"storefront/src/app/[locale]/(main)/page.tsx",
         "B":"backend/src/api/vendor/example/route.ts"}
BASE = {"A":b"old A\n", "B":b"old B\n"}
GREEN = {"A":b"new A\n", "B":b"new B\n"}
BAD = {"A":b"wrong A\n", "B":b"wrong B\n"}
IMAGE = "sha256:" + "1"*64
HARNESS = b"// trusted fixture harness\n"


def b64(raw):
    return base64.b64encode(raw).decode()


def response(choice, finish="stop"):
    return encode({"choices":[{"finish_reason":finish,"message":{"content":encode({"choice":choice})}}]}).encode()


class Checker:
    def __init__(self):
        self.identity = {"image":IMAGE, "harness_sha256":digest(HARNESS)}
        self.calls = []
        self.bad_integration = False
        self.fail = False
        self.bad_binding = False

    def __call__(self, snapshot):
        self.calls.append(dict(snapshot))
        if self.fail:
            raise RuntimeError("dependency infrastructure unavailable")
        hashes = {n:digest(raw) for n,raw in snapshot.items()}
        if self.bad_binding:
            hashes["A"] = "0"*64
        checks = {n:{"behavior":raw == GREEN[n], "preserved":raw != BAD[n]}
                  for n,raw in snapshot.items()}
        checks["integration"] = {"compose":not self.bad_integration}
        return {"artifacts":hashes, "checks":checks}


class StagedDevelopmentTests(unittest.TestCase):
    def setUp(self):
        f = owner_fixtures.DevelopmentAgentTests()
        f.setUp()
        self.addCleanup(f.doCleanups)
        self.f = f
        for name in ("fbm-coder-19","owner-task-dispatch"):
            (f.root / name).mkdir()
            (f.root / name / "PAUSED").touch()
        (f.root / "fbm-coder-19/worker.lock").touch()
        self.systemd = fedora_fixtures.FakeSystemd()
        self.runner = fedora_fixtures.StagedRunner(f.root, self.systemd)
        self.root = self.runner.root / "prepared"
        self.root.mkdir(mode=0o700)
        self.checker = Checker()
        pack = {"request":f.request, "base_commit":github_fixtures.BASE_COMMIT, "capacity":2,
                "image":IMAGE, "harness_sha256":digest(HARNESS), "integration_checks":["compose"],
                "tasks":[{"id":n,"path":PATHS[n],"base":b64(BASE[n]),
                          "choices":{"one":b64(GREEN[n]),"two":b64(BAD[n])},
                          "requirements":"Repair behavior and preserve controls.",
                          "checks":["behavior","preserved"],"reference":"one","reviewed":["one","two"]}
                         for n in "AB"]}
        raw = encode(pack).encode()
        self.pack = pack
        self.pin = digest(raw)
        (self.root / "pack.json").write_bytes(raw)
        (self.root / "test.mjs").write_bytes(HARNESS)
        self.work = PreparedWork(self.root, self.pin, f.o, self.checker)
        self.api = github_fixtures.API()
        self.api.blobs = {blob_sha(v):v for v in BASE.values()}
        self.api.trees[github_fixtures.BASE_TREE] = {
            **{PATHS[n]:("100644","blob",blob_sha(BASE[n])) for n in "AB"},
            ".github/workflows/ci.yml":("100644","blob","c"*40)}
        self.stage = self.connect(self.runner,self.work)

    def connect(self, runner, work):
        runner.prompt, runner.grade = work.prompt, work.grade
        return StagedDevelopment(work,runner)

    def approve(self):
        with self.f.o._transaction() as db:
            _,identity,policy = self.f.o._owner(db,self.f.request)
        return self.f.o.approval(identity,policy,self.work.plan["tasks"],2)

    def prepare(self):
        return self.stage.prepare(self.approve(),self.api)

    def finish(self, selections):
        wave = self.f.o.active_wave(self.f.request)
        _,job,_,_ = self.runner._identity(self.f.request,wave)
        rows = []
        for i,n in enumerate(wave["tasks"],1):
            case = "AB"[i-1]
            agent = "agent-"+str(i)
            d = job/"run"/agent/"01-independent-review"
            d.mkdir(parents=True)
            prompt = (job/f"prompt-{case}.txt").read_bytes()
            req = encode({"messages":[{"role":"user","content":prompt.decode()}],
                          "max_tokens":4096,"cache_prompt":False}).encode()
            seal(d.parent/"01-independent-review.request.json",req)
            raw = response(selections[n])
            seal(d/"response.json",raw)
            rows.append({"case":case,"agent":agent,"assignment_sha256":digest(prompt),
                         "request_sha256":digest(req),"response_sha256":digest(raw),
                         "complete_submission":True,"finish_reason":"stop","quality_graded":False})
        seal(job/"receipt.json",{"stage":"MODEL-LAB-07D-G-I-J-TDD-WAVE","completed":True,
              "error":None,"production_modified":False,"model_promoted":False,"agents":rows})
        self.systemd.properties.update(MainPID="0",SubState="exited")

    def publication_approval(self):
        return {"request":self.f.request,"repository":REPO,"base_branch":"main",
                "base_commit":github_fixtures.BASE_COMMIT,"ci_reviewed":True,
                "files":{PATHS[n]:{"base_sha256":digest(BASE[n]),"artifact_sha256":digest(GREEN[n])}
                         for n in "AB"}}

    def test_combined_owner_wave_retry_restart_review_and_draft(self):
        self.prepare()
        self.assertEqual(len(self.checker.calls),2)
        self.assertEqual(self.stage.tick()["state"],"launched")
        self.assertEqual(self.stage.tick()["state"],"pending")
        self.finish({"A":"one","B":"two"})
        # Actual grade's first pass fails B, then composes A with original B.
        result = self.stage.tick()
        self.assertEqual(result["retry"],["B"])
        self.assertEqual(self.f.o.view(self.f.request)["tasks"]["A"]["state"],"verified")
        self.assertEqual(self.checker.calls[-1],{"A":GREEN["A"],"B":BASE["B"]})
        # Reconstruct trusted pack and runtime as after controller restart.
        self.runner = fedora_fixtures.StagedRunner(self.f.root,self.systemd)
        self.work = PreparedWork(self.root,self.pin,self.f.o,self.checker)
        self.stage = self.connect(self.runner,self.work)
        self.assertEqual(self.stage.tick()["state"],"launched")
        self.assertEqual(self.f.o.active_wave(self.f.request)["tasks"],["B"])
        self.finish({"B":"one"})
        self.assertEqual(self.stage.tick()["state"],"awaiting_review")
        self.assertEqual(self.checker.calls[-1],GREEN)
        self.assertEqual(self.f.o.review_artifact(self.f.request,PATHS["A"]),GREEN["A"])
        self.assertEqual(self.f.o.review_artifact(self.f.request,PATHS["B"]),GREEN["B"])
        self.assertEqual(self.systemd.launches,2)
        receipt = self.stage.publish(self.publication_approval(),self.api)
        self.assertTrue(receipt["draft"])
        calls = len(self.checker.calls)
        self.assertEqual(receipt,self.stage.publish(self.publication_approval(),self.api))
        self.assertEqual(len(self.checker.calls),calls)
        self.assertEqual(self.api.writes.count("draft"),1)
        self.assertEqual(self.api.refs["main"],github_fixtures.BASE_COMMIT)

    def test_preflight_red_green_and_binding(self):
        self.checker.bad_binding = True
        with self.assertRaisesRegex(ValueError,"artifact binding"):
            self.prepare()
        self.assertFalse((self.root/"preflight.json").exists())
        self.checker.bad_binding = False
        self.prepare()
        self.prepare()
        self.assertEqual(len(self.checker.calls),3)  # failed check + successful red/green
        self.assertEqual(self.systemd.launches,0)

    def test_moved_source_or_wrong_bytes_block_preflight(self):
        self.api.refs["main"] = "d"*40
        with self.assertRaisesRegex(ValueError,"main moved"):
            self.prepare()
        self.api.refs["main"] = github_fixtures.BASE_COMMIT
        self.api.blobs[blob_sha(BASE["A"])] = b"different"
        with self.assertRaisesRegex(ValueError,"source bytes"):
            self.prepare()
        self.assertEqual(self.checker.calls,[])
        self.assertEqual(self.api.writes,[])

    def test_pack_and_preflight_tamper_block_launch(self):
        self.prepare()
        with (self.root/"pack.json").open("ab") as out:
            out.write(b" ")
        with self.assertRaisesRegex(ValueError,"pack changed"):
            self.stage.tick()
        self.assertEqual(self.systemd.launches,0)

    def test_infrastructure_failure_is_not_model_retry(self):
        self.prepare()
        self.stage.tick()
        self.finish({"A":"one","B":"one"})
        self.checker.fail = True
        with self.assertRaisesRegex(RuntimeError,"infrastructure"):
            self.stage.tick()
        self.assertEqual(self.f.o.active_wave(self.f.request)["tasks"],["A","B"])
        self.checker.fail = False
        self.assertEqual(self.stage.tick()["state"],"awaiting_review")
        self.assertEqual(self.systemd.launches,1)

    def test_final_composition_failure_blocks_remote_mutation(self):
        self.prepare()
        self.stage.tick()
        self.finish({"A":"one","B":"one"})
        self.stage.tick()
        self.checker.bad_integration = True
        with self.assertRaisesRegex(ValueError,"final composition"):
            self.stage.publish(self.publication_approval(),self.api)
        self.assertEqual(self.api.writes,[])

    def test_strict_choice_and_literal_route_paths(self):
        self.assertEqual(parse_choice(response("one")),"one")
        for raw in [response("one", "length"), b'{"choices":[{"finish_reason":"stop","message":{"content":"{}"}}]}',
                    b'{"choices":[{"finish_reason":"stop","message":{"content":"{\\"choice\\":\\"one\\",\\"choice\\":\\"two\\"}"}}]}']:
            with self.assertRaises((ValueError,TypeError)):
                parse_choice(raw)
        self.assertTrue(source_path(PATHS["A"]))
        for path in ["storefront/src/../x.ts","storefront/src//x.ts",
                     "storefront/src/$(cmd).ts","storefront/src/[x]/.env.ts"]:
            self.assertFalse(source_path(path))

    def test_pinned_image_command_and_cleanup(self):
        calls = []
        cid = "2"*64
        def run(args, timeout):
            calls.append(args)
            if args[:3] == ["docker","image","inspect"]:
                return encode([{"Id":IMAGE,"Config":{"Volumes":None,"WorkingDir":"/app"}}]).encode()
            if args[:2] == ["docker","create"]:
                return cid.encode()
            if args[:3] == ["docker","start","-a"]:
                return b"IBIS_CHECK="+encode(self.checker(BASE)).encode()+b"\n"
            if args[:3] == ["docker","container","inspect"]:
                label = next(x for x in calls[1] if x.startswith("ibis.development.check=")).split("=",1)[1]
                return encode([{"Id":cid,"Image":IMAGE,"State":{"Running":False,"ExitCode":0},
                                "Config":{"Labels":{"ibis.development.check":label}}}]).encode()
            if args[:3] == ["docker","rm","-f"]:
                self.assertEqual(args[-1],cid)
                return b""
            raise AssertionError(args)
        checks = NodeImageChecks(self.root,IMAGE,digest(HARNESS),run=run)
        self.assertEqual(checks(BASE)["artifacts"],{n:digest(v) for n,v in BASE.items()})
        create = calls[1]
        for value in ["--pull=never","--network","none","--read-only","--cap-drop","ALL",
                      "--security-opt","no-new-privileges",IMAGE]:
            self.assertIn(value,create)
        self.assertEqual(create.count("-v"),1)
        self.assertTrue(create[create.index("-v")+1].endswith(":/lab:ro,Z"))
        self.assertEqual(calls[-1],["docker","rm","-f",cid])
        (self.root/"test.mjs").write_bytes(b"changed")
        with self.assertRaisesRegex(RuntimeError,"harness changed"):
            checks(BASE)


if __name__ == "__main__":
    unittest.main()
