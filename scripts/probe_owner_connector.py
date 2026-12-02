
import hashlib, json, sqlite3, sys
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler

base = "http://ibis-ledger:8090"
def scan(value):
    if isinstance(value, str) and value.lstrip().startswith(("{", "[")):
        try:
            value = json.loads(value)
        except ValueError:
            return
    if isinstance(value, dict):
        if str(value.get("url", "")).rstrip("/") == base:
            yield value
        for item in value.values():
            yield from scan(item)
    elif isinstance(value, list):
        for item in value:
            yield from scan(item)

keys = set()
with sqlite3.connect("file:/app/backend/data/webui.db?mode=ro", uri=True) as db:
    for (value,) in db.execute("SELECT value FROM config"):
        for conn in scan(value):
            key = conn.get("key") or conn.get("api_key")
            if isinstance(key, str) and key:
                keys.add(key)
assert len(keys) == 1, "Expected one private-ledger credential"
key = keys.pop()

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None

http = build_opener(ProxyHandler({}), NoRedirect())
def call(path, body=None, auth=True):
    assert path.startswith("/") and not path.startswith("//")
    headers = {"Authorization": "Bearer " + key} if auth else {}
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode()
    try:
        with http.open(Request(base + path, data=data, headers=headers), timeout=20) as response:
            return response.status, json.load(response)
    except HTTPError as error:
        return error.code, None

def ok(path):
    status, body = call(path)
    assert status == 200, f"Authenticated read failed with HTTP {status}"
    return body

paths = {entry["get"].get("operationId"): path for path, entry in ok("/openapi.json")["paths"].items() if "get" in entry}
tasks = ok(paths["list_owner_tasks"])["tasks"]
assert call(paths["list_owner_tasks"], auth=False)[0] in (401, 403)
reports = {}
for row in tasks:
    status, result = call(paths["read_owner_report"].replace("{task_id}", row["id"]))
    if status == 200:
        assert result["task"] == row
        reports[row["id"]] = hashlib.sha256(result["saved_report"].encode()).hexdigest()
    else:
        assert status == 404 and row["status"] != "completed"
        reports[row["id"]] = None
if sys.argv[1] == "after":
    schema = ok("/openapi.json")["paths"]
    assert schema["/followups"]["post"]["operationId"] == "create_owner_followup"
    assert schema["/followups/control"]["post"]["operationId"] == "control_owner_followup"
    assert call("/followups/control", {}, auth=False)[0] in (401,403)
    assert call("/followups/control", {})[0] == 422
    assert call("/followups/control", {"request_name":"coder40-missing", "control_id":"coder40-reject", "action":"pause"})[0] == 404
    assert paths["read_owner_task_by_request"] == "/tasks/by-request"
    path = paths["read_owner_task_by_request"] + "?" + urlencode({"request_name": "fbm-storefront-region-routing-001"})
    assert call(path, auth=False)[0] in (401, 403)
    assert ok(path)["task"]["id"] == "c6cbb8aa-e130-48d5-97d7-ea0c01c5f5bf"
    assert call("/tasks/by-request?request_name=coder36-missing")[0] == 404
    payload = {"request": "coder36-scope-check", "parent_request": "coder36-missing",
               "instruction": "Check rejection", "acceptance": "Reject unapproved scope"}
    assert call("/followups", payload, auth=False)[0] in (401, 403)
    assert call("/followups", {})[0] == 422
    assert call("/followups", payload)[0] == 409
print(json.dumps({"tasks": sorted(tasks, key=lambda r: r["id"]), "reports": reports}))
