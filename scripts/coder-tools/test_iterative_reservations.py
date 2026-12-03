import json
import shutil
import unittest

import iterative_reservations as workflow
from qualify_reservation_benchmark import review_messages
from reservation_benchmark import BASELINE, REFERENCE
from test_reservation_benchmark import run_local, response


def planning(files):
    return {"steps": [{"area": area, "path": path, "quote": files[path].splitlines()[0],
                      "change": "Repair this area to satisfy all public behavioral requirements."}
                     for area, path in workflow.AREAS.items()]}


def reviewing(files, disposition="approve"):
    return {"disposition": disposition, "limitations": "Same model; no execution or hidden results available.",
        "observations": [{"area": area, "path": path, "quote": files[path].splitlines()[0],
                          "comment": "Candidate-source observation for host verification."}
                         for area, path in workflow.AREAS.items()]}


def report(passed=True):
    return {"passed": passed, "runtime_exit": 0, "assertions": 20,
            "groups": [{"name": name, "passed": passed, **({} if passed else {"error": "Public contract violation"})}
                       for name in sorted(workflow.GROUPS)]}


class WorkflowTests(unittest.TestCase):
    def setup_callbacks(self, patches, verify=None, disposition="approve"):
        requests = []; current = {}; patch_queue = iter(patches)
        def request(label, kind, messages, tokens):
            requests.append({"label": label, "kind": kind, "messages": messages})
            if kind == "plan": return response(planning(BASELINE))
            if kind == "candidate":
                current.clear(); current.update(next(patch_queue))
                return response({"files": dict(current)})
            return response(reviewing(current, disposition))
        if verify is None: verify = lambda label, files, seed: report(files == REFERENCE)
        return request, verify, requests

    def run_workflow(self, patches, verify=None, disposition="approve"):
        request, verify, requests = self.setup_callbacks(patches, verify, disposition)
        evidence = {}
        final = workflow.workflow(request, verify, BASELINE, {}, 604334591, 818239071, evidence, review_messages)
        return evidence, requests, final

    def broken(self, suffix):
        files = dict(BASELINE); files["keys.mjs"] += "\n" * suffix
        return files

    def test_schema_enforces_shape_while_host_keeps_independent_validation(self):
        for kind in ("plan", "candidate", "review"):
            value = workflow.response_format(kind)
            self.assertEqual(value["type"], "json_schema")
            self.assertIs(value["json_schema"]["strict"], True)
            self.assertIs(value["json_schema"]["schema"]["additionalProperties"], False)
        with self.assertRaises(ValueError): workflow.response_format("shell")
        candidate = workflow.response_format("candidate")["json_schema"]["schema"]["properties"]["files"]
        self.assertEqual(set(candidate["required"]), set(BASELINE))
        bad = planning(BASELINE); bad["steps"][0]["quote"] = "invented source"
        with self.assertRaises(ValueError): workflow.plan(response(bad), BASELINE)
        raw = response(planning(BASELINE))
        raw["choices"][0]["message"]["content"] = "```json\n" + raw["choices"][0]["message"]["content"] + "\n```"
        with self.assertRaises(ValueError): workflow.plan(raw, BASELINE)

    def test_two_failed_patches_exhaust_budget_even_when_reviewer_approves(self):
        evidence, requests, final = self.run_workflow([self.broken(1), self.broken(2)])
        self.assertIs(evidence["passed"], False)
        self.assertEqual(len(evidence["attempts"]), 2)
        self.assertEqual([r["kind"] for r in requests], ["plan", "candidate", "candidate", "review"])
        self.assertNotIn("unrevealed_sequence", evidence)

    def test_unrevealed_failure_cannot_trigger_another_repair_or_be_overridden_by_review(self):
        seen = []
        def verify(label, files, seed):
            seen.append((label, seed))
            return report(label != "unrevealed")
        evidence, requests, _ = self.run_workflow([REFERENCE], verify)
        self.assertIs(evidence["passed"], False)
        self.assertEqual(seen, [("candidate-1", 604334591), ("unrevealed", 818239071)])
        self.assertEqual([r["kind"] for r in requests], ["plan", "candidate", "review"])

    def test_reviewer_sees_no_plan_test_feedback_or_seed(self):
        evidence, requests, _ = self.run_workflow([self.broken(1), REFERENCE])
        self.assertTrue(evidence["passed"])
        repair = requests[2]["messages"][1]["content"]
        self.assertIn("trusted_development_feedback", repair)
        self.assertIn("development_failures", repair)
        review = requests[-1]["messages"]
        self.assertEqual([message["role"] for message in review], ["system", "user"])
        for secret in ("604334591", "818239071", "trusted_development_feedback", '"steps":'):
            self.assertNotIn(secret, json.dumps(review))
        for request in requests:
            self.assertNotIn("604334591", json.dumps(request["messages"]))
            self.assertNotIn("818239071", json.dumps(request["messages"]))

    def test_runtime_failure_or_unchanged_code_cannot_trigger_an_unbounded_retry(self):
        request, verify, requests = self.setup_callbacks([self.broken(1)], lambda *args: {"passed": False, "runtime_error": "fault"})
        with self.assertRaises(ValueError):
            workflow.workflow(request, verify, BASELINE, {}, 12, 13, {}, review_messages)
        self.assertEqual([r["kind"] for r in requests], ["plan", "candidate"])
        request, verify, requests = self.setup_callbacks([BASELINE])
        with self.assertRaisesRegex(ValueError, "unchanged"):
            workflow.workflow(request, verify, BASELINE, {}, 12, 13, {}, review_messages)
        self.assertEqual(len(requests), 2)

    def test_review_rejection_equal_seeds_or_incomplete_host_report_cannot_qualify(self):
        evidence, _, _ = self.run_workflow([REFERENCE], disposition="needs_changes")
        self.assertFalse(evidence["passed"])
        for changed in ({"groups": []}, {"passed": 1}, {"assertions": True}, {"runtime_exit": False}):
            self.assertFalse(workflow.host_passed(report() | changed))
        request, verify, requests = self.setup_callbacks([REFERENCE])
        with self.assertRaises(ValueError):
            workflow.workflow(request, verify, BASELINE, {}, 1, 1, {}, review_messages)
        self.assertEqual(requests, [])

    @unittest.skipUnless(shutil.which("node"), "Trusted real Node fixtures required")
    def test_actual_node_failed_candidate_then_reference_repair_passes_both_sequences(self):
        def verify(label, files, seed):
            result = run_local(files, seed); result["runtime_exit"] = 0
            return result
        evidence, requests, final = self.run_workflow([self.broken(1), REFERENCE], verify)
        self.assertTrue(evidence["passed"], evidence)
        self.assertFalse(evidence["attempts"][0]["development"]["passed"])
        self.assertEqual(final, REFERENCE)
        self.assertTrue(evidence["unrevealed_sequence"]["passed"])


if __name__ == "__main__": unittest.main()
