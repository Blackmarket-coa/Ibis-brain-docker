"""Trusted-host only, opt-in FBM draft publication. Never imported by workers."""
import base64
import hashlib
import http.client
import json
import re
from urllib.parse import quote, urlencode

REPO = "Blackmarket-coa/free-black-market"
BASE = "main"
MAX_FILE = 2**20
MAX_REPLY = 32 * 2**20
PREFIXES = ("backend/src/", "storefront/src/", "vendor-panel/src/", "admin-panel/src/")


class PublicationBlocked(ValueError):
    pass


def require(ok, message):
    if not ok:
        raise PublicationBlocked(message)


def hex_digest(value, n):
    return type(value) is str and re.fullmatch(r"[0-9a-f]{%d}" % n, value) is not None


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def blob_sha(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def source_path(path):
    return (type(path) is str and len(path) <= 240 and path.startswith(PREFIXES)
            and re.fullmatch(r"[A-Za-z0-9_./-]+", path)
            and all(x and not x.startswith(".") for x in path.split("/"))
            and path.endswith((".ts", ".tsx", ".js", ".jsx", ".css")))


def decode_blob(value):
    require(type(value) is str and len(value) <= 2 * MAX_FILE, "artifact encoding")
    try:
        raw = base64.b64decode(value, validate=True)
    except (ValueError, TypeError):
        raise PublicationBlocked("invalid base64") from None
    require(0 < len(raw) <= MAX_FILE, "artifact size")
    return raw


def validate_approval(approval):
    require(type(approval) is dict and set(approval) == {
        "request", "repository", "base_branch", "base_commit", "files", "ci_reviewed"
    }, "approval schema")
    require(approval["repository"] == REPO and approval["base_branch"] == BASE
            and approval["ci_reviewed"] is True and hex_digest(approval["base_commit"], 40)
            and type(approval["request"]) is str
            and re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,119}", approval["request"]), "approval scope")
    files = approval["files"]
    require(type(files) is dict and 0 < len(files) <= 32, "files")
    for path, entry in files.items():
        require(source_path(path) and type(entry) is dict and set(entry) == {"base_sha256", "artifact_sha256"}
                and all(hex_digest(v, 64) for v in entry.values())
                and entry["base_sha256"] != entry["artifact_sha256"], "file approval")
    # Detach from caller-owned mutable data.
    return json.loads(canonical(approval))


class OwnerReviewSource:
    """Bridge to the authenticated review reader, on the trusted host only."""
    def __init__(self, reader):
        self.reader = reader

    def snapshot(self, request):
        # Imported only at actual use, so this module can land independently of
        # the review API. Never use an HTTP client for this trusted plan binding.
        from .review import read_snapshot
        owner = self.reader.owner
        status = self.reader.status(request)
        with read_snapshot(owner.database) as db:
            row, identity, policy_sha = owner._owner(db, request)
            rec = db.execute("SELECT approval,plan FROM owner_development_plans WHERE request=?",
                             (request,)).fetchone()
            require(rec is not None and row["status"] == "awaiting_review", "owner review state")
            plan, approval = json.loads(rec["plan"]), json.loads(rec["approval"])
            require(approval == owner.approval(identity, policy_sha, plan["tasks"], plan["capacity"]),
                    "changed approved plan")
            bases = {t["writes"][0]: t["base"] for t in plan["tasks"]}
        require(status == self.reader.status(request), "review changed")
        return status, bases

    def artifact(self, request, path):
        return self.reader.artifact(request, path)


class GitHubDraftAPI:
    """Narrow HTTPS transport; no redirects, proxy, shell, arbitrary URLs or merge API."""
    def __init__(self, token):
        require(type(token) is str and 0 < len(token) <= 1024
                and re.fullmatch(r"[A-Za-z0-9_]+", token), "missing or invalid credential")
        self._token = token

    def _call(self, method, endpoint, payload=None, missing=False):
        conn = http.client.HTTPSConnection("api.github.com", timeout=30)
        try:
            conn.request(method, "/repos/" + REPO + endpoint,
                         body=None if payload is None else canonical(payload),
                         headers={"Authorization": "Bearer " + self._token,
                                  "Accept": "application/vnd.github+json",
                                  "Content-Type": "application/json",
                                  "X-GitHub-Api-Version": "2022-11-28",
                                  "User-Agent": "ibis-draft-publisher"})
            response = conn.getresponse()
            if missing and response.status == 404:
                return None
            require(response.status in (200, 201), "GitHub request failed: %s" % response.status)
            raw = response.read(MAX_REPLY + 1)
            require(len(raw) <= MAX_REPLY, "GitHub response too large")
            return json.loads(raw)
        finally:
            conn.close()

    def ref(self, branch):
        value = self._call("GET", "/git/ref/heads/" + quote(branch, safe="/"), missing=True)
        if value is None:
            return None
        require(value["ref"] == "refs/heads/" + branch and value["object"]["type"] == "commit",
                "ref identity")
        return value["object"]["sha"]

    def commit(self, sha):
        return self._call("GET", "/git/commits/" + sha)

    def tree(self, sha):
        return self._call("GET", "/git/trees/" + sha + "?recursive=1")

    def blob(self, sha):
        value = self._call("GET", "/git/blobs/" + sha)
        require(value["sha"] == sha and value["encoding"] == "base64", "blob response")
        return decode_blob(value["content"].replace("\n", ""))

    def create_blob(self, raw):
        return self._call("POST", "/git/blobs", {
            "content": base64.b64encode(raw).decode(), "encoding": "base64"})["sha"]

    def create_tree(self, base, entries):
        return self._call("POST", "/git/trees", {"base_tree": base, "tree": entries})["sha"]

    def create_commit(self, base, tree, message):
        return self._call("POST", "/git/commits", {
            "message": message, "parents": [base], "tree": tree})["sha"]

    def create_ref(self, branch, sha):
        self._call("POST", "/git/refs", {"ref": "refs/heads/" + branch, "sha": sha})

    def prs(self, branch):
        return self._call("GET", "/pulls?" + urlencode({
            "state": "all", "head": REPO.split("/")[0] + ":" + branch,
            "base": BASE, "per_page": 100}))

    def create_draft(self, branch, title, body):
        self._call("POST", "/pulls", {"head": branch, "base": BASE, "draft": True,
                                    "maintainer_can_modify": False, "title": title, "body": body})


def leaves(api, sha):
    require(hex_digest(sha, 40), "tree sha")
    tree = api.tree(sha)
    require(tree["sha"] == sha and tree["truncated"] is False, "incomplete tree")
    result = {}
    seen = set()
    for item in tree["tree"]:
        p = item["path"]
        require(type(p) is str and p not in seen and hex_digest(item["sha"], 40), "tree entry")
        seen.add(p)
        if item["type"] != "tree":
            result[p] = (item["mode"], item["type"], item["sha"])
    return result


def publish_draft(approval, source, api):
    """Only invoke with a separate trusted-host approval, not model/request input.

    A deterministic request branch is the remote idempotency fence. Objects may
    be orphaned on errors; an existing branch is never updated or deleted.
    """
    a = validate_approval(approval)
    request, base, files = a["request"], a["base_commit"], a["files"]
    intent = sha256(canonical(a))
    branch = "ibis/development-" + sha256(canonical([REPO, request]))
    message = "IBIS verified development " + intent
    title = "IBIS verified development: " + request
    body = "Verified staged artifacts. Intent SHA-256: " + intent + "\n\nDraft only; owner review required. No deployment authorization."
    want = {p: entry["artifact_sha256"] for p, entry in files.items()}

    def current_review():
        status, bases = source.snapshot(request)
        require(status["request"] == request and status["owner_status"] == "awaiting_review"
                and status["scheduler_initialized"] is True and status["deployment_authorized"] is False
                and status["publication_index"] == want
                and bases == {p: e["base_sha256"] for p, e in files.items()}
                and len(status["tasks"]) == len(files)
                and all(t["state"] == "verified" for t in status["tasks"].values()), "review binding changed")

    def current_base():
        require(api.ref(BASE) == base, "approved main moved")

    def check_pr(pr, head):
        require(pr["state"] == "open" and pr["draft"] is True
                and pr["head"]["ref"] == branch and pr["head"]["sha"] == head
                and pr["head"]["repo"]["full_name"] == REPO
                and pr["base"]["ref"] == BASE and pr["base"]["sha"] == base
                and pr["base"]["repo"]["full_name"] == REPO
                and pr["title"] == title and pr["body"] == body
                and type(pr["number"]) is int and pr["number"] > 0, "existing PR mismatch")
        return {"request": request, "repository": REPO, "base_commit": base,
                "head_commit": head, "branch": branch, "pr_number": pr["number"],
                "url": "https://github.com/" + REPO + "/pull/" + str(pr["number"]),
                "intent_sha256": intent, "draft": True, "deployment_authorized": False}

    current_review()
    current_base()
    commit = api.commit(base)
    require(commit["sha"] == base, "base commit identity")
    base_tree = commit["tree"]["sha"]
    old = leaves(api, base_tree)
    expected = dict(old)
    contents = {}
    for path, entry in files.items():
        require(path in old and old[path][:2] == ("100644", "blob"), "existing regular file required")
        before = api.blob(old[path][2])
        require(blob_sha(before) == old[path][2] and sha256(before) == entry["base_sha256"], "base bytes changed")
        artifact = source.artifact(request, path)
        require(artifact["request"] == request and artifact["path"] == path
                and artifact["sha256"] == want[path] and artifact["deployment_authorized"] is False, "artifact identity")
        raw = decode_blob(artifact["content_base64"])
        require(sha256(raw) == want[path], "artifact bytes changed")
        contents[path] = raw
        expected[path] = ("100644", "blob", blob_sha(raw))

    def check_head(head):
        require(hex_digest(head, 40), "head sha")
        value = api.commit(head)
        require(value["sha"] == head and value["message"] == message
                and [p["sha"] for p in value["parents"]] == [base]
                and leaves(api, value["tree"]["sha"]) == expected, "existing branch conflict")

    head = api.ref(branch)
    prs = api.prs(branch)
    require(type(prs) is list and len(prs) <= 1, "ambiguous PR")
    if prs:
        require(head is not None, "PR branch missing")
        check_head(head)
        current_review()
        current_base()
        return check_pr(prs[0], head)
    if head is None:
        current_review()
        current_base()
        entries = []
        for path, raw in contents.items():
            sha = api.create_blob(raw)
            require(sha == expected[path][2], "created blob mismatch")
            entries.append({"path": path, "mode": "100644", "type": "blob", "sha": sha})
        tree = api.create_tree(base_tree, entries)
        require(leaves(api, tree) == expected, "created tree mismatch")
        head = api.create_commit(base, tree, message)
        check_head(head)
        current_review()
        current_base()
        api.create_ref(branch, head)
    else:
        check_head(head)
    require(api.ref(branch) == head, "branch changed")
    current_review()
    current_base()
    # Recheck after a lost response or competing publisher; never blindly open
    # another PR for a previously observed request branch.
    prs = api.prs(branch)
    require(type(prs) is list and len(prs) <= 1, "ambiguous PR")
    if not prs:
        api.create_draft(branch, title, body)
    prs = api.prs(branch)
    require(type(prs) is list and len(prs) == 1 and api.ref(branch) == head, "unconfirmed draft")
    current_review()
    current_base()
    return check_pr(prs[0], head)
