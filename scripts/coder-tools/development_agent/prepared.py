"""Initial bounded, test-first development pack, for the trusted host only.

A planner freezes actual source bytes, finite host-authored choices, independent
check names, reviewed choices and a pinned harness. Model output selects a
choice; it cannot provide executable code, paths, commands or test receipts.
"""
import base64
import difflib
import json
import os
from pathlib import Path
import re

from .contracts import classify_attempt
from .draft_publisher import source_path, hex_digest, publish_draft, OwnerReviewSource
from .fedora import seal, read
from .review import DevelopmentReviewReader
from .scheduler import digest, encode

MAX_FILE = 2**20
MAX_PACK = 16 * MAX_FILE


def require(ok, message):
    if not ok:
        raise ValueError(message)


def strict_json(raw):
    def unique(items):
        out = {}
        for k, v in items:
            require(k not in out, "duplicate JSON key")
            out[k] = v
        return out
    return json.loads(raw, object_pairs_hook=unique)


def data(value):
    require(type(value) is str and len(value) <= 2 * MAX_FILE, "file encoding")
    raw = base64.b64decode(value, validate=True)
    require(0 < len(raw) <= MAX_FILE, "file size")
    raw.decode("utf-8")
    require(b"\r" not in raw and b"\0" not in raw, "text source required")
    return raw


def check_names(names):
    return (type(names) is list and 0 < len(names) <= 128
            and all(type(n) is str and re.fullmatch(r"[a-zA-Z0-9_.-]{1,100}", n) for n in names)
            and len(set(names)) == len(names))


def parse_choice(response):
    value = strict_json(response)
    require(type(value) is dict and type(value.get("choices")) is list
            and len(value["choices"]) == 1, "response choice")
    choice = value["choices"][0]
    require(choice.get("finish_reason") == "stop" and type(choice.get("message")) is dict
            and not choice["message"].get("tool_calls"), "incomplete or tool response")
    content = choice["message"].get("content")
    require(type(content) is str and len(content) <= 512, "submission size")
    content = content.strip()
    fence = re.fullmatch(r"```(?:json)?[ \t]*\n(.*?)\n```", content, re.S)
    if fence:
        content = fence.group(1)
    submission = strict_json(content)
    require(type(submission) is dict and set(submission) == {"choice"}
            and type(submission["choice"]) is str, "exact choice object")
    return submission["choice"]


class PreparedWork:
    def __init__(self, directory, expected_sha256, owner, checker):
        self.root = Path(directory).resolve(strict=True)
        require(self.root.is_dir() and self.root.stat().st_uid == os.getuid()
                and self.root.stat().st_mode & 0o077 == 0, "private pack directory required")
        self.pin = expected_sha256
        raw = read(self.root / "pack.json", MAX_PACK)
        require(hex_digest(self.pin, 64) and digest(raw) == self.pin, "pack hash mismatch")
        self.pack = strict_json(raw)
        p = self.pack
        require(type(p) is dict and set(p) == {"request", "base_commit", "capacity", "tasks",
                "integration_checks", "harness_sha256", "image"}, "pack schema")
        require(type(p["request"]) is str and re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,119}", p["request"])
                and hex_digest(p["base_commit"], 40) and type(p["capacity"]) is int
                and p["capacity"] in (1, 2) and hex_digest(p["harness_sha256"], 64)
                and type(p["image"]) is str and re.fullmatch(r"sha256:[0-9a-f]{64}", p["image"])
                and check_names(p["integration_checks"]), "pack identity")
        require(type(p["tasks"]) is list and 1 <= len(p["tasks"]) <= 2, "initial two-task envelope")
        require(checker.identity == {"image": p["image"], "harness_sha256": p["harness_sha256"]},
                "test dependency binding")
        self.owner, self.checker = owner, checker
        self.tasks, paths = {}, set()
        for t in p["tasks"]:
            require(type(t) is dict and set(t) == {"id", "path", "base", "requirements",
                    "choices", "reference", "reviewed", "checks"}, "task schema")
            n = t["id"]
            require(type(n) is str and n in ("A", "B") and n not in self.tasks
                    and source_path(t["path"]) and t["path"] not in paths
                    and type(t["requirements"]) is str and 0 < len(t["requirements"]) <= 8000
                    and check_names(t["checks"]), "task identity")
            paths.add(t["path"])
            before = data(t["base"])
            require(type(t["choices"]) is dict and 2 <= len(t["choices"]) <= 8
                    and all(type(k) is str and re.fullmatch(r"[a-z0-9_-]{1,32}", k) for k in t["choices"]), "choices")
            choices = {k: data(v) for k, v in t["choices"].items()}
            require(len(set(choices.values())) == len(choices), "ambiguous choice bytes")
            require(type(t["reviewed"]) is list and t["reviewed"]
                    and all(type(k) is str and k in choices and choices[k] != before for k in t["reviewed"])
                    and len(set(t["reviewed"])) == len(t["reviewed"])
                    and t["reference"] in t["reviewed"], "trusted independent review")
            self.tasks[n] = {**t, "base":before, "choices":choices}
        self.plan = {"tasks":[{"id":n,"requires":[],"writes":[t["path"]],"base":digest(t["base"])}
                              for n,t in self.tasks.items()], "capacity":p["capacity"]}
        self.base = {n:t["base"] for n,t in self.tasks.items()}
        self.reference = {n:t["choices"][t["reference"]] for n,t in self.tasks.items()}

    def _pin(self):
        require(digest(read(self.root / "pack.json", MAX_PACK)) == self.pin, "prepared pack changed")
        require(self.checker.identity == {"image":self.pack["image"], "harness_sha256":self.pack["harness_sha256"]},
                "checker identity changed")

    def _receipt(self, snapshot, receipt):
        require(type(receipt) is dict and set(receipt) == {"artifacts", "checks"}
                and receipt["artifacts"] == {n:digest(raw) for n,raw in snapshot.items()}, "test artifact binding")
        expected = {n:t["checks"] for n,t in self.tasks.items()}
        expected["integration"] = self.pack["integration_checks"]
        checks = receipt["checks"]
        require(type(checks) is dict and set(checks) == set(expected), "test groups")
        for n, names in expected.items():
            row = checks[n]
            require(type(row) is dict and set(row) == set(names)
                    and all(type(v) is bool for v in row.values()), "complete boolean checks required")
        return checks

    def _test(self, snapshot):
        self._pin()
        receipt = self.checker(dict(snapshot))
        checks = self._receipt(snapshot, receipt)
        self._pin()
        return receipt, checks

    def _preflight(self, receipt):
        require(receipt["pack_sha256"] == self.pin, "preflight binding")
        red = self._receipt(self.base, receipt["baseline"])
        green = self._receipt(self.reference, receipt["reference"])
        require(all(not all(red[n].values()) for n in self.tasks)
                and all(red["integration"].values())
                and all(all(row.values()) for row in green.values()), "independent red-green/integration gate")

    def prepare(self):
        self._pin()
        path = self.root / "preflight.json"
        if not path.exists():
            red, _ = self._test(self.base)
            green, _ = self._test(self.reference)
            receipt = {"pack_sha256":self.pin, "baseline":red, "reference":green}
            self._preflight(receipt)
            seal(path, receipt)
        receipt = strict_json(read(path))
        self._preflight(receipt)
        return receipt

    def _ready(self, request):
        self._pin()
        require(request == self.pack["request"], "request mismatch")
        self._preflight(strict_json(read(self.root / "preflight.json")))

    def register(self, approval):
        """Caller supplies the separate approved owner identity/policy/graph."""
        self._ready(self.pack["request"])
        return self.owner.register(self.pack["request"], self.plan["tasks"], self.plan["capacity"], approval)

    def prompt(self, request, task, binding):
        self._ready(request)
        require(task in self.tasks and type(binding) is dict and set(binding) == {"attempt","lease"}
                and type(binding["attempt"]) is int and binding["attempt"] in (1,2)
                and hex_digest(binding["lease"], 64), "prompt binding")
        t = self.tasks[task]
        choices = {}
        for name, raw in t["choices"].items():
            choices[name] = "".join(difflib.unified_diff(t["base"].decode().splitlines(True),
                                  raw.decode().splitlines(True), fromfile="before", tofile="after"))
        prompt = ("Choose the exact approved edit that satisfies the requirements. "
                  "Return only a JSON object with one key choice, whose value is a listed ID. "
                  "No code, tools, prose, or additional keys.\n"
                  + encode({"path":t["path"],"requirements":t["requirements"],"choices":choices}))
        if binding["attempt"] == 2:
            prompt += "\nThe first submission did not pass the independent gate; reconsider all requirements."
        raw = prompt.encode()
        require(0 < len(raw) <= MAX_FILE, "prompt bound")
        return raw

    def _previous(self, request, wave):
        # Poll/grade runs outside the owner launch transaction. Never call
        # this from prompt(), which executes under the owner lock.
        with self.owner._transaction() as db:
            row, plan, scheduler, _ = self.owner._open(db, request, {"queued"})
            require(plan == self.plan and scheduler.snapshot()["active"] == wave, "claimed plan/wave mismatch")
            view = self.owner._view(row, plan, scheduler)
        previous = {}
        for n,t in self.tasks.items():
            if view["tasks"][n]["state"] == "verified":
                sha = view["publication_index"][t["path"]]
                matches = [t["choices"][k] for k in t["reviewed"] if digest(t["choices"][k]) == sha]
                require(len(matches) == 1, "prior verified artifact outside approved pack")
                previous[n] = matches[0]
        return previous

    def grade(self, request, wave, responses):
        self._ready(request)
        require(type(responses) is dict and set(responses) == set(wave["tasks"]), "wave responses")
        prior = self._previous(request, wave)
        candidates = {}
        for n,r in responses.items():
            require(type(r) is dict and set(r) == {"response","complete"} and type(r["complete"]) is bool
                    and type(r["response"]) is bytes and 0 < len(r["response"]) <= MAX_FILE, "raw response binding")
            if r["complete"]:
                try:
                    choice = parse_choice(r["response"])
                    if choice in self.tasks[n]["reviewed"]:
                        candidates[n] = self.tasks[n]["choices"][choice]
                except (ValueError, TypeError, KeyError, AttributeError):
                    pass  # Invalid model submission, not infrastructure failure.
        good = dict(candidates)
        if good:
            _, checks = self._test({**self.base, **prior, **good})
            good = {n:raw for n,raw in good.items() if all(checks[n].values())}
            if good and good != candidates:
                # A failed candidate must not remain in the tested composition.
                _, checks = self._test({**self.base, **prior, **good})
            if (not all(checks["integration"].values())
                    or any(not all(checks[n].values()) for n in (*prior, *good))):
                good = {}
        records = {}
        for n in wave["tasks"]:
            raw = good.get(n, self.base[n])
            ok = n in good
            r = responses[n]["response"]
            records[n] = {"response":r, "response_sha":digest(r), "artifact":raw,
                "origin":"trusted finite pack "+self.pin,
                "checks":classify_attempt(True,True,True,True,ok),
                "receipt":{"task_id":n, "base":digest(self.base[n]), **wave["bindings"][n],
                    "artifact_sha":digest(raw), "changed_paths":[self.tasks[n]["path"]],
                    "tests_passed":ok,"review_passed":ok,"integration_passed":ok}}
        return records

    def publish(self, approval, api):
        """Separate approved publication action; never called by supervisor.advance."""
        request = self.pack["request"]
        self._ready(request)
        require(approval["request"] == request and approval["base_commit"] == self.pack["base_commit"],
                "publication pack mismatch")
        reader = DevelopmentReviewReader(self.owner.database, self.owner.policy, self.owner.directory)
        source = OwnerReviewSource(reader)
        status, bases = source.snapshot(request)
        require(bases == {t["path"]:digest(t["base"]) for t in self.tasks.values()}, "publication plan mismatch")
        snapshot = {}
        for n,t in self.tasks.items():
            value = status["publication_index"][t["path"]]
            matches = [t["choices"][k] for k in t["reviewed"] if digest(t["choices"][k]) == value]
            require(len(matches) == 1, "unreviewed publication artifact")
            snapshot[n] = matches[0]
        # One final composed regression against exact reviewed bytes before
        # any remote write. Seal it before publication so lost-response replay
        # does not rerun the same tests or create another model request.
        path = self.root / "publication-check.json"
        if not path.exists():
            result, checks = self._test(snapshot)
            require(all(all(row.values()) for row in checks.values()), "final composition failed")
            seal(path, {"pack_sha256":self.pin,"result":result})
        evidence = strict_json(read(path))
        require(evidence["pack_sha256"] == self.pin, "publication check pack mismatch")
        checks = self._receipt(snapshot, evidence["result"])
        require(all(all(row.values()) for row in checks.values()), "final composition failed")
        return publish_draft(approval, source, api)
