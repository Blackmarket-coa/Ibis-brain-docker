"""Fixed human-authored decomposition of the disclosed synthetic coding task."""
import json

import iterative_reservations as checks
import reservation_contracts as contracts
from reservation_benchmark import CONTRACT

PHASES = (
    {"name": "identity", "path": "keys.mjs", "required": ("keys",),
     "focus": "Implement the exact ordered owner/request identity contract. Validate both non-empty primitive strings. "
              "Distinct tuples must not collide, including meaningful delimiter characters, Unicode and whitespace. "
              "Repeated calls for the same tuple must yield the same reusable identity key; preserve the public API."},
    {"name": "inventory", "path": "inventory.mjs", "required": ("keys", "invalid_quantities", "conservation", "rollback_interleaving"),
     "focus": "Implement Inventory's validation, atomic stock conservation and operation-local rollback contract. "
              "Review what can interleave when beforeCommit suspends or throws. All successful overlapping takes "
              "must respect available stock; a failure must not undo another success. Preserve unknown-SKU and return behavior."},
    {"name": "reservations", "path": "reservations.mjs", "required": tuple(sorted(checks.GROUPS)),
     "focus": "Implement Reservations' exact-pair idempotency contract using the existing public APIs. "
              "Validate every call, coalesce matching pending payloads, reject different pending and completed "
              "payloads, return the same exact frozen receipt after success, and permit retry after a failed take. "
              "Keep independent owners distinct and avoid any extra inventory consumption."},
)


def prompt(phase):
    return (CONTRACT.split("Change only keys.mjs", 1)[0]
            + "\nThis is a fixed, human-authored staged development experiment. Current stage: " + phase["name"]
            + ". Edit ONLY " + phase["path"] + "; the other two files are readable context and mounted read-only. "
            + "Use Aider SEARCH/REPLACE blocks. Do not create tests, change other files or request another completion. "
            + "Use built-in JavaScript primitives and relative imports among the three existing files only; "
            + "no process/global access, eval, dynamic loading, dependencies, I/O or shell commands.\nStage focus: "
            + phase["focus"])


def phase_passed(report, phase):
    groups = report.get("groups", [])
    if (type(report.get("runtime_exit")) is not int or report["runtime_exit"] != 0
            or type(report.get("assertions")) is not int or report["assertions"] <= 0
            or not isinstance(groups, list) or len(groups) != 10
            or any(not isinstance(g, dict) or type(g.get("passed")) is not bool for g in groups)
            or {g.get("name") for g in groups} != checks.GROUPS
            or type(report.get("passed")) is not bool
            or report["passed"] != all(g["passed"] for g in groups)):
        raise ValueError("Incomplete or inconsistent host result cannot advance a stage")
    observed = {g["name"]: g["passed"] for g in groups}
    return all(observed[name] for name in phase["required"])


def workflow(author, verify, review, initial, dev_seed, holdout_seed, evidence, checkpoint=lambda: None):
    if (any(type(n) is not int or not 0 <= n < 2**53 for n in (dev_seed, holdout_seed))
            or dev_seed == holdout_seed):
        raise ValueError("Distinct bounded development/unrevealed sequence identities are required")
    evidence.update(passed=False, attempts=[], max_author_generations=3, max_repairs=0,
                    max_review_generations=1, plan_origin="Fixed human-authored public-contract stages",
                    stage_plan=[{"name": p["name"], "path": p["path"], "required": list(p["required"])} for p in PHASES])
    current = dict(initial); development = None
    for index, phase in enumerate(PHASES, 1):
        evidence["author_attempts_started"] = index
        evidence["active_stage"] = phase["name"]; checkpoint()
        files, metadata = author(phase, prompt(phase), dict(current))
        selected = contracts.candidate({"choices": [{"finish_reason": "stop", "message": {
            "role": "assistant", "content": json.dumps({"files": files})}}]})
        if selected[phase["path"]] == current[phase["path"]]:
            raise ValueError("Stage returned unchanged source; no repair or later stage allowed")
        if any(selected[name] != current[name] for name in current if name != phase["path"]):
            raise ValueError("Stage changed a file outside its declared write scope")
        development = verify("stage-" + phase["name"], selected, dev_seed)
        accepted = phase_passed(development, phase)
        current = selected
        evidence["attempts"].append({"phase": phase["name"], "path": phase["path"],
            "phase_passed": accepted, "development": development, "author": metadata})
        checkpoint()
        if not accepted:
            evidence["stop_reason"] = "Required cumulative stage checks failed; no repair or later-stage generation"
            break
    if len(evidence["attempts"]) == 3 and checks.host_passed(development):
        evidence["active_stage"] = "unrevealed"; checkpoint()
        evidence["unrevealed_sequence"] = verify("unrevealed", current, holdout_seed)
    evidence["active_stage"] = "fresh-review"; checkpoint()
    evidence["review"] = contracts.review(review(current), current)
    evidence["passed"] = (len(evidence["attempts"]) == 3 and all(a["phase_passed"] for a in evidence["attempts"])
                          and checks.host_passed(development)
                          and checks.host_passed(evidence.get("unrevealed_sequence", {}))
                          and evidence["review"]["disposition"] == "approve")
    evidence["active_stage"] = "complete"; checkpoint()
    return current
