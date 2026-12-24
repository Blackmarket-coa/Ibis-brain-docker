"""Offline tests of the trusted draft-only boundary and lost-response recovery."""
import base64
import copy
import json
import unittest
from unittest.mock import patch

from development_agent.draft_publisher import (
    BASE, REPO, GitHubDraftAPI, OwnerReviewSource, PublicationBlocked,
    blob_sha, publish_draft, sha256,
)

PATH = "backend/src/api/vendor/example/route.ts"
BASE_COMMIT = "a" * 40
BASE_TREE = "b" * 40
OLD, NEW = b"old source\n", b"new source\n"


class Source:
    def __init__(self):
        self.data = {"request": "repair-1", "owner_status": "awaiting_review",
                     "scheduler_initialized": True, "deployment_authorized": False,
                     "publication_index": {PATH: sha256(NEW)},
                     "tasks": {"A": {"state": "verified", "attempts": 1}}}
        self.bases = {PATH: sha256(OLD)}
        self.raw = NEW

    def snapshot(self, request):
        return copy.deepcopy(self.data), dict(self.bases)

    def artifact(self, request, path):
        return {"request": request, "path": path, "sha256": sha256(NEW),
                "deployment_authorized": False, "content_base64": base64.b64encode(self.raw).decode()}


class API:
    def __init__(self):
        self.refs = {BASE: BASE_COMMIT}
        self.blobs = {blob_sha(OLD): OLD}
        self.trees = {BASE_TREE: {PATH: ("100644", "blob", blob_sha(OLD)),
                                  ".github/workflows/ci.yml": ("100644", "blob", "c"*40)}}
        self.commits = {BASE_COMMIT: {"sha": BASE_COMMIT, "tree": {"sha": BASE_TREE}}}
        self.writes = []
        self.pulls = []
        self.corrupt_tree = False
        self.lost_ref = False
        self.lost_pr = False
        self.before_branch = lambda: None

    def ref(self, branch):
        return self.refs.get(branch)

    def commit(self, sha):
        return self.commits[sha]

    def tree(self, sha):
        return {"sha": sha, "truncated": False,
                "tree": [{"path": p, "mode": m, "type": t, "sha": s}
                         for p, (m, t, s) in self.trees[sha].items()]}

    def blob(self, sha):
        return self.blobs[sha]

    def create_blob(self, raw):
        self.writes.append("blob")
        self.blobs[blob_sha(raw)] = raw
        return blob_sha(raw)

    def create_tree(self, base, entries):
        self.writes.append("tree")
        tree = dict(self.trees[base])
        for x in entries:
            tree[x["path"]] = (x["mode"], x["type"], x["sha"])
        if self.corrupt_tree:
            tree[".github/workflows/ci.yml"] = ("100644", "blob", "d"*40)
        self.trees["e"*40] = tree
        return "e"*40

    def create_commit(self, base, tree, message):
        self.writes.append("commit")
        self.commits["f"*40] = {"sha": "f"*40, "message": message,
                                  "parents": [{"sha": base}], "tree": {"sha": tree}}
        self.before_branch()
        return "f"*40

    def create_ref(self, branch, sha):
        self.writes.append("ref")
        if branch in self.refs:
            raise RuntimeError("already exists")
        self.refs[branch] = sha
        if self.lost_ref:
            raise OSError("lost response")

    def prs(self, branch):
        return copy.deepcopy(self.pulls)

    def create_draft(self, branch, title, body):
        self.writes.append("draft")
        self.pulls.append({"number": 42, "state": "open", "draft": True, "title": title, "body": body,
                           "head": {"ref": branch, "sha": self.refs[branch], "repo":{"full_name": REPO}},
                           "base": {"ref": BASE, "sha": self.refs[BASE], "repo":{"full_name": REPO}}})
        if self.lost_pr:
            raise OSError("lost response")


class DraftPublisherTests(unittest.TestCase):
    def setUp(self):
        self.s, self.api = Source(), API()
        self.a = {"request": "repair-1", "repository": REPO, "base_branch": BASE,
                  "base_commit": BASE_COMMIT, "ci_reviewed": True,
                  "files": {PATH: {"base_sha256": sha256(OLD), "artifact_sha256": sha256(NEW)}}}

    def run_publish(self):
        return publish_draft(self.a, self.s, self.api)

    def reject(self):
        with self.assertRaises(PublicationBlocked):
            self.run_publish()

    def test_exact_draft_and_idempotent_replay(self):
        first = self.run_publish()
        self.assertEqual(first, self.run_publish())
        self.assertEqual(self.api.writes, ["blob", "tree", "commit", "ref", "draft"])
        self.assertEqual(self.api.blobs[blob_sha(NEW)], NEW)
        self.assertTrue(first["draft"])
        self.assertFalse(first["deployment_authorized"])
        self.assertEqual(self.api.refs[BASE], BASE_COMMIT)

    def test_approval_scope_and_noop(self):
        for key, value in [("repository", "elsewhere/repo"), ("ci_reviewed", False),
                           ("base_branch", "release"), ("request", "bad/request"),
                           ("base_commit", "A"*40)]:
            with self.subTest(key=key):
                previous = self.a[key]
                self.a[key] = value
                self.reject()
                self.a[key] = previous
        for p in [".github/workflows/x.ts", "backend/src/../x.ts", "backend/src/.env.js",
                  "backend/src/package.json", "backend/src//x.ts"]:
            with self.subTest(path=p):
                self.a["files"][p] = self.a["files"].pop(PATH)
                self.reject()
                self.a["files"][PATH] = self.a["files"].pop(p)
        self.a["files"][PATH]["artifact_sha256"] = sha256(OLD)
        self.reject()
        self.assertEqual(self.api.writes, [])

    def test_review_state_and_plan_binding(self):
        for key, value in [("owner_status", "paused"), ("deployment_authorized", True),
                           ("scheduler_initialized", False), ("request", "other"),
                           ("publication_index", {}), ("tasks", {"A": {"state": "failed"}})]:
            with self.subTest(key=key):
                old = self.s.data[key]
                self.s.data[key] = value
                self.reject()
                self.s.data[key] = old
        self.s.bases[PATH] = "0"*64
        self.reject()
        self.assertEqual(self.api.writes, [])

    def test_bad_artifact_and_base_bytes(self):
        self.s.raw = b"other"
        self.reject()
        self.s.raw = NEW
        self.api.blobs[blob_sha(OLD)] = b"bad"
        self.reject()
        self.assertEqual(self.api.writes, [])

    def test_symlink_and_truncated_tree(self):
        original = self.api.trees[BASE_TREE][PATH]
        self.api.trees[BASE_TREE][PATH] = ("120000", "blob", original[2])
        self.reject()
        self.api.trees[BASE_TREE][PATH] = original
        with patch.object(self.api, "tree", return_value={"sha": BASE_TREE, "truncated": True}):
            self.reject()
        self.assertEqual(self.api.writes, [])

    def test_corrupt_tree_never_published(self):
        self.api.corrupt_tree = True
        self.reject()
        self.assertEqual(self.api.writes, ["blob", "tree"])

    def test_main_move_and_review_revocation_before_ref(self):
        self.api.refs[BASE] = "0"*40
        self.reject()
        self.assertEqual(self.api.writes, [])
        self.api.refs[BASE] = BASE_COMMIT
        self.api.before_branch = lambda: self.s.data.update(owner_status="cancelled")
        self.reject()
        self.assertEqual(self.api.writes, ["blob", "tree", "commit"])

    def test_lost_ref_response_recovers_without_second_ref(self):
        self.api.lost_ref = True
        with self.assertRaises(OSError):
            self.run_publish()
        self.assertTrue(self.run_publish()["draft"])
        self.assertEqual(self.api.writes.count("ref"), 1)

    def test_lost_pr_response_recovers_without_second_draft(self):
        self.api.lost_pr = True
        with self.assertRaises(OSError):
            self.run_publish()
        self.assertEqual(self.run_publish()["pr_number"], 42)
        self.assertEqual(self.api.writes.count("draft"), 1)

    def test_ready_closed_or_changed_pr_is_not_reopened(self):
        self.run_publish()
        for key, value in [("draft", False), ("state", "closed"), ("body", "different")]:
            old = self.api.pulls[0][key]
            self.api.pulls[0][key] = value
            self.reject()
            self.api.pulls[0][key] = old
        self.assertEqual(self.api.writes.count("draft"), 1)

    def test_foreign_branch_never_overwritten(self):
        receipt = self.run_publish()
        self.api.commits[receipt["head_commit"]]["message"] = "foreign"
        self.reject()
        self.assertEqual(self.api.writes.count("ref"), 1)

    def test_actual_owner_review_bridge(self):
        from test_development_agent import DevelopmentAgentTests
        from development_agent.review import DevelopmentReviewReader
        f = DevelopmentAgentTests()
        f.setUp()
        self.addCleanup(f.doCleanups)
        f.register()
        f.tick()
        wave = f.active()
        f.runner.results[(f.request, wave["id"])] = f.result(wave, {"A", "B"})
        self.assertEqual(f.tick()["state"], "awaiting_review")
        bridge = OwnerReviewSource(DevelopmentReviewReader(f.db, f.policy, f.plans))
        status, bases = bridge.snapshot(f.request)
        self.assertEqual(status["publication_index"], {
            "src/A.py": sha256(b"candidate-A"), "src/B.py": sha256(b"candidate-B")})
        self.assertEqual(bases, {t["writes"][0]: t["base"] for t in f.tasks})
        self.assertEqual(bridge.artifact(f.request, "src/A.py")["sha256"], sha256(b"candidate-A"))
        f.control("cancel", "cancel-test")
        with self.assertRaises(PublicationBlocked):
            bridge.snapshot(f.request)

    def test_transport_only_draft_create_and_no_redirect(self):
        api = GitHubDraftAPI("fixture_token")
        with patch("development_agent.draft_publisher.http.client.HTTPSConnection") as factory:
            client = factory.return_value
            client.getresponse.return_value.status = 201
            client.getresponse.return_value.read.return_value = b"{}"
            api.create_draft("ibis/development-test", "title", "body")
            factory.assert_called_once_with("api.github.com", timeout=30)
            method, url = client.request.call_args.args
            self.assertEqual((method, url), ("POST", "/repos/" + REPO + "/pulls"))
            self.assertIs(json.loads(client.request.call_args.kwargs["body"])["draft"], True)
            client.getresponse.return_value.status = 302
            self.assertRaises(PublicationBlocked, api.create_draft, "b", "t", "body")
            self.assertEqual(client.request.call_count, 2)
        self.assertFalse(hasattr(api, "merge"))


if __name__ == "__main__":
    unittest.main()
