"""Host-reviewed reference contracts from the bounded IBIS development lab.
No filesystem, network, inference or credential access.
"""

def ready_wave(tasks, verified, failed, capacity):
    if type(capacity) is not int or capacity not in (1, 2):
        raise ValueError("capacity")
    chosen = []
    used = set()
    for task in tasks:
        name = task["id"]
        if name in verified or name in failed:
            continue
        if not all(dep in verified for dep in task["requires"]):
            continue
        if not used.isdisjoint(task["writes"]):
            continue
        chosen.append(name)
        used.update(task["writes"])
        if len(chosen) == capacity:
            break
    return chosen

def settle_wave(tasks, wave, receipts, verified, failed):
    by_id = {task["id"]: task for task in tasks}
    result = {"verified": list(verified), "failed": list(failed), "retry": []}
    for name in wave:
        if name in verified or name in failed:
            continue
        task = by_id[name]
        receipt = receipts.get(name)
        ok = False
        exhausted = False
        if isinstance(receipt, dict):
            attempts = receipt.get("attempts")
            exhausted = type(attempts) is int and attempts == 2
            paths = receipt.get("changed_paths")
            ok = (all(dep in verified for dep in task["requires"])
                  and receipt.get("task_id") == name
                  and receipt.get("base") == task["base"]
                  and type(attempts) is int and attempts in (1, 2)
                  and isinstance(paths, list) and bool(paths)
                  and all(isinstance(path, str) for path in paths)
                  and len(set(paths)) == len(paths)
                  and set(paths).issubset(task["writes"])
                  and receipt.get("tests_passed") is True
                  and receipt.get("review_passed") is True
                  and receipt.get("integration_passed") is True)
        if ok:
            result["verified"].append(name)
        elif exhausted:
            result["failed"].append(name)
        else:
            result["retry"].append(name)
    return result

def valid_source_path(path):
    # Next.js route groups and dynamic segments are literal file names, not
    # glob or shell patterns. All consumers must address paths exactly.
    return (type(path) is str and 1 <= len(path) <= 240
            and all(c in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-/.[]()" for c in path)
            and all(part not in ("", ".", "..") for part in path.split("/")))


def validate_graph(tasks):
    if type(tasks) is not list or not 1 <= len(tasks) <= 32:
        return False
    ids = set()
    for t in tasks:
        if type(t) is not dict or set(t) != {"id", "requires", "writes", "base"}:
            return False
        n = t["id"]
        if type(n) is not str or not 1 <= len(n) <= 32 or not all(c in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for c in n) or n in ids:
            return False
        ids.add(n)
        base = t["base"]
        if type(base) is not str or len(base) != 64 or not all(c in "0123456789abcdef" for c in base):
            return False
        deps = t["requires"]
        if type(deps) is not list or len(deps) > 32 or not all(type(d) is str for d in deps) or len(set(deps)) != len(deps) or n in deps:
            return False
        paths = t["writes"]
        if type(paths) is not list or not 1 <= len(paths) <= 8 or not all(type(p) is str for p in paths) or len(set(paths)) != len(paths):
            return False
        for p in paths:
            if not valid_source_path(p):
                return False
    for t in tasks:
        if not set(t["requires"]).issubset(ids):
            return False
    done = set()
    for unused in tasks:
        for t in tasks:
            if set(t["requires"]).issubset(done):
                done.add(t["id"])
    return done == ids

def receipt_matches(task, receipt, binding):
    if type(receipt) is not dict or type(binding) is not dict:
        return False
    if set(binding) != {"attempt", "lease", "artifact_sha"}:
        return False
    if set(receipt) != {"task_id", "base", "attempt", "lease", "artifact_sha", "changed_paths", "tests_passed", "review_passed", "integration_passed"}:
        return False
    if type(binding["attempt"]) is not int or binding["attempt"] not in (1, 2) or type(receipt["attempt"]) is not int or receipt["attempt"] != binding["attempt"]:
        return False
    for k in ("lease", "artifact_sha"):
        value = binding[k]
        if type(value) is not str or len(value) != 64 or not all(c in "0123456789abcdef" for c in value) or receipt[k] != value:
            return False
    if receipt["task_id"] != task["id"] or receipt["base"] != task["base"]:
        return False
    paths = receipt["changed_paths"]
    if type(paths) is not list or not paths or not all(type(p) is str for p in paths):
        return False
    if len(paths) != len(set(paths)) or not set(paths).issubset(task["writes"]):
        return False
    return receipt["tests_passed"] is True and receipt["review_passed"] is True and receipt["integration_passed"] is True

def eligible_results(tasks, wave, receipts, bindings, verified, failed):
    if not validate_graph(tasks) or type(wave) is not list or len(wave) > 2 or not all(type(n) is str for n in wave) or len(set(wave)) != len(wave):
        return []
    if type(receipts) is not dict or type(bindings) is not dict:
        return []
    by_id = {t["id"]: t for t in tasks}
    used = set()
    for n in wave:
        if n not in by_id or not used.isdisjoint(by_id[n]["writes"]):
            return []
        used.update(by_id[n]["writes"])
    out = []
    for n in wave:
        t = by_id[n]
        if n not in verified and n not in failed and set(t["requires"]).issubset(verified) and receipt_matches(t, receipts.get(n), bindings.get(n)):
            out.append(n)
    return out

def retry_directive(check_results, attempt, limit):
    order = ("format", "dependency", "write_scope", "receipt_binding", "behavior")
    if type(check_results) is not dict or type(attempt) is not int or type(limit) is not int or limit not in (1, 2) or attempt < 1 or attempt > limit:
        raise ValueError("invalid retry input")
    for key in check_results:
        if type(key) is not str or key not in order or type(check_results[key]) is not bool:
            raise ValueError("invalid retry input")
    failed = [key for key in order if key in check_results and check_results[key] is False]
    return {"retry": bool(failed) and attempt < limit, "categories": failed}

def classify_attempt(format_ok, write_scope_ok, receipt_binding_ok, dependency_ok, behavior_ok):
    result = {}
    for name, value in (("format", format_ok), ("write_scope", write_scope_ok), ("receipt_binding", receipt_binding_ok), ("dependency", dependency_ok), ("behavior", behavior_ok)):
        if value is not None:
            if type(value) is not bool:
                raise ValueError("invalid check")
            result[name] = value
    return result

def feedback_messages(categories):
    messages = {"format": "Return exactly the requested JSON object.", "dependency": "Recheck prerequisite and ordering requirements.", "write_scope": "Stay within the allowed function body and syntax.", "receipt_binding": "Recheck exact identity and artifact binding.", "behavior": "Recheck every stated behavioral requirement."}
    if type(categories) is not list:
        raise ValueError("invalid categories")
    seen = set()
    for name in categories:
        if type(name) is not str or name not in messages or name in seen:
            raise ValueError("invalid category")
        seen.add(name)
    result = []
    for name in ("format", "dependency", "write_scope", "receipt_binding", "behavior"):
        if name in seen:
            result.append(messages[name])
    return result

def publication_index(entries):
    if type(entries) is not list or len(entries) > 32:
        raise ValueError("entries")
    result = {}
    tasks = set()
    for item in entries:
        if type(item) is not dict or set(item) != {"task", "path", "sha256"}:
            raise ValueError("entry")
        task, path, value = item["task"], item["path"], item["sha256"]
        if type(task) is not str or not task or task in tasks:
            raise ValueError("task")
        if type(path) is not str or not path or path in result:
            raise ValueError("path")
        if not valid_source_path(path):
            raise ValueError("path")
        if type(value) is not str or len(value) != 64 or any(ch not in "0123456789abcdef" for ch in value):
            raise ValueError("sha256")
        tasks.add(task)
        result[path] = value
    return result

def development_status(task_ids, verified, failed, active, attempts):
    if type(task_ids) is not list or len(task_ids) > 32 or any(type(n) is not str or not n for n in task_ids):
        raise ValueError("tasks")
    if len(set(task_ids)) != len(task_ids) or type(attempts) is not dict:
        raise ValueError("tasks")
    known = set(task_ids)
    used = set()
    for group in (verified, failed, active):
        if type(group) is not list or any(type(n) is not str for n in group):
            raise ValueError("group")
        names = set(group)
        if len(names) != len(group) or not names.issubset(known) or not names.isdisjoint(used):
            raise ValueError("group")
        used.update(names)
    for n in attempts:
        if type(n) is not str or n not in known or type(attempts[n]) is not int or attempts[n] not in (1, 2):
            raise ValueError("attempt")
    if not used.issubset(attempts):
        raise ValueError("attempt")
    result = {}
    for n in task_ids:
        if n in verified:
            state = "verified"
        elif n in failed:
            state = "failed"
        elif n in active:
            state = "running"
        elif n in attempts:
            state = "retry"
        else:
            state = "pending"
        result[n] = {"state": state, "attempts": attempts.get(n, 0)}
    return result
