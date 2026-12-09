"""CODER-68: one isolated split-GGUF load and schema-constrained chat smoke test."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time

import acquire_coder_next as acquisition

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "coder-tools"))
import qualify_model_tools as isolation

ACQUISITION_SHA = "1e744f5927175743825ed6fb1318b06bffa4e539aabe4459901623451e23cc00"
ACQUISITION_PATH = "coder-tools/model-acquisition.roeidqig/manifest.json"
ENGINE_REVISION = "918fe468dbaae80bcdaf975c1b368023f2578ead"
ALIAS = "Qwen-Coder-Next-Smoke"
HTTP = r'''
const http = require('node:http');
const path = process.argv[1], post = path === '/v1/chat/completions';
let sent = false;
function finish(status, body) {
  if (!sent) { sent = true; process.stdout.write(JSON.stringify({status, body})); }
}
const req = http.request({hostname:'127.0.0.1', port:8080, path,
  method:post?'POST':'GET', headers:post?{'Content-Type':'application/json'}:{}}, res => {
  const chunks = []; let bytes = 0;
  res.on('data', chunk => {
    bytes += chunk.length;
    if (bytes > 262144) { finish(0, {}); res.destroy(); req.destroy(); }
    else chunks.push(chunk);
  });
  res.on('end', () => { try { finish(res.statusCode, JSON.parse(Buffer.concat(chunks).toString('utf8'))); }
                        catch { finish(0, {}); } });
  res.on('error', () => finish(0, {}));
});
req.setTimeout(post?300000:3000, () => { finish(0, {}); req.destroy(); });
req.on('error', () => finish(0, {}));
if (post) process.stdin.pipe(req); else req.end();
'''


def read_acquisition(base):
    path = base / ACQUISITION_PATH
    if path.resolve(strict=True) != path or acquisition.regular(path) > 65536:
        raise ValueError("Acquisition receipt is not the exact bounded regular file")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != ACQUISITION_SHA:
        raise ValueError("Acquisition receipt differs from owner-supplied SHA-256")
    report = json.loads(data)
    expected = [{k: a[k] for k in ("name", "size", "sha256")}
                for a in acquisition.artifacts()]
    if (report.get("stage") != "coder-next-acquisition-67"
            or report.get("passed") is not True
            or report.get("models_evaluated") is not False
            or report.get("model_qualified") is not False
            or report.get("services_changed") is not False
            or report.get("revision") != acquisition.REVISION
            or report.get("repo") != acquisition.REPO
            or report.get("quantization") != "Q4_K_M"
            or report.get("artifacts") != expected
            or report.get("error_type") is not None):
        raise ValueError("Acquisition fields do not bind all four exact artifacts")
    return report


def verify_model(base, check):
    directory = base / "models" / acquisition.QUANT
    acquisition.safe_directory(directory)
    specs = acquisition.artifacts()
    if {p.name for p in directory.iterdir()} != {s["name"] for s in specs}:
        raise ValueError("Model directory has missing, partial or unexpected files")
    for spec in specs:
        path = directory / spec["name"]
        if acquisition.regular(path) != spec["size"]:
            raise ValueError("Model shard size differs")
        print("Verifying existing shard:", spec["name"], flush=True)
        if acquisition.hash_file(path, check) != spec["sha256"]:
            raise ValueError("Model shard digest differs")
    return directory


def memory_available():
    values = dict(line.split(':', 1) for line in Path('/proc/meminfo').read_text().splitlines())
    value = int(values['MemAvailable'].split()[0]) * 1024
    if value < 128 * 1024**3:
        raise ValueError("At least 128 GiB available RAM required before starting the 96 GiB test")
    return value


def verify_images(docker=isolation.docker):
    result = {}
    for name, image in (("engine", isolation.ENGINE), ("http_client", isolation.NODE)):
        row = json.loads(docker("image", "inspect", image))[0]
        if (row["Architecture"] != "amd64" or image not in row.get("RepoDigests", [])
                or not row["Id"].startswith("sha256:")):
            raise ValueError("Existing immutable image identity/architecture differs")
        if name == "engine" and (row["Config"].get("Labels") or {}).get(
                "org.opencontainers.image.revision") != ENGINE_REVISION:
            raise ValueError("Existing engine source revision differs")
        result[name] = {"id": row["Id"], "digest": image}
    return result


def packet():
    return {"model": ALIAS, "messages": [{"role": "user",
            "content": "Return JSON with status set to READY."}],
            "temperature": 0, "seed": 1, "max_tokens": 32, "stream": False,
            "response_format": {"type": "json_schema", "json_schema": {
                "name": "smoke", "strict": True, "schema": {"type": "object",
                "properties": {"status": {"type": "string", "enum": ["READY"]}},
                "required": ["status"], "additionalProperties": False}}}}


def verify_response(reply):
    if reply.get("status") != 200:
        raise ValueError("Chat smoke HTTP request did not succeed")
    body = reply["body"]
    choices = body.get("choices")
    if not isinstance(choices, list) or len(choices) != 1:
        raise ValueError("Expected exactly one chat choice")
    choice = choices[0]
    message = choice.get("message", {})
    usage = body.get("usage", {})
    content = message.get("content")
    if (choice.get("finish_reason") != "stop" or message.get("role") != "assistant"
            or message.get("tool_calls") or not isinstance(content, str)
            or len(content) > 256 or json.loads(content) != {"status": "READY"}
            or type(usage.get("completion_tokens")) is not int
            or not 1 <= usage["completion_tokens"] <= 32):
        raise ValueError("Incomplete or inconsistent constrained chat smoke response")
    return usage


def request(session, client, path, label, body=None):
    output = session.work / (label + ".json")
    with output.open("wb") as out, (session.work / (label + ".stderr")).open("wb") as err:
        process = subprocess.Popen(["docker", "exec", "-i", client, "node", "-e", HTTP, path],
                                   stdin=subprocess.PIPE, stdout=out, stderr=err)
        try:
            if body is not None:
                process.stdin.write(json.dumps(body).encode())
            process.stdin.close()
            session.wait(process, 330 if body is not None else 12)
        finally:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=10)
    if acquisition.regular(output) > 300000:
        raise ValueError("Oversized HTTP transport result")
    return json.loads(output.read_text())


def smoke(session, directory, report, docker=isolation.docker, http=request,
          clock=time.monotonic, sleep=time.sleep):
    report["active_phase"] = "create-isolated-engine"
    first = acquisition.artifacts()[0]["name"]
    engine = session.create("engine", isolation.ENGINE,
        ["--mount", f"type=bind,src={directory},dst=/models,readonly"],
        ["-m", "/models/" + first, "--alias", ALIAS,
         "--host", "127.0.0.1", "--port", "8080", "-t", "16", "-c", "2048",
         "-np", "1", "-b", "128", "-ub", "128", "-n", "32", "--jinja"],
        memory=96 * 1024**3, cpus=None, mounts={"/models": (str(directory), False)})
    print("Emergency stop (this isolated test only): docker stop -t 3", engine, flush=True)
    docker("start", engine)
    client = session.create("http", isolation.NODE, [], ["sleep", "2700"],
                            network="container:" + engine, memory=192 * 1024**2,
                            cpus=1, uid="65534:65534")
    docker("start", client)
    report["active_phase"] = "load-and-warmup"
    deadline = clock() + 600
    poll = 0
    while True:
        session.guard()
        if not json.loads(docker("inspect", engine))[0]["State"]["Running"]:
            raise ValueError("Existing engine exited while loading; inspect retained engine log")
        response = http(session, client, "/health", "health")
        if response.get("status") == 200 and response.get("body") == {"status": "ok"}:
            break
        if clock() >= deadline:
            raise TimeoutError("Existing engine load/warmup readiness exceeded 600 seconds")
        if poll % 6 == 0:
            print("Loading isolated candidate; health HTTP:", response.get("status"), flush=True)
        poll += 1
        sleep(5)
    report["active_phase"] = "inspect-chat-template"
    props = http(session, client, "/props", "props")
    template = props.get("body", {}).get("chat_template")
    if props.get("status") != 200 or not isinstance(template, str) or not template.strip():
        raise ValueError("Loaded engine did not expose a nonempty chat template")
    report["chat_template_sha256"] = hashlib.sha256(template.encode()).hexdigest()
    report["engine_ready"] = True
    session.guard()
    (session.work / "request.json").write_text(json.dumps(packet(), indent=2) + "\n")
    report["chat_smoke_requests"] = 1
    report["models_evaluated"] = True
    report["active_phase"] = "one-constrained-chat"
    report["usage"] = verify_response(http(session, client, "/v1/chat/completions", "response", packet()))
    session.guard()
    report["compatibility_smoke_passed"] = True


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True, type=Path)
    args = parser.parse_args()
    base = args.base.absolute()
    acquisition.guard(base, base / "models")
    read_acquisition(base)
    images = verify_images()  # image inspect only: --pull=never in all subsequent creates
    root = base / "coder-tools"
    acquisition.safe_directory(root)
    with os.fdopen(acquisition.private_open(base / "fbm-coder-19/worker.lock",
                                          os.O_RDWR | os.O_CREAT), "r+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with (root / "coder-68-once").open("x") as marker:
            work = Path(tempfile.mkdtemp(prefix="model-compatibility.", dir=root))
            marker.write(str(work) + "\n")
        print("=== CODER-68: existing-engine compatibility smoke only ===", flush=True)
        print("Evidence:", work, flush=True)
        report = {"stage": "coder-next-compatibility-68", "passed": False,
                  "compatibility_smoke_passed": False, "engine_ready": False,
                  "models_evaluated": False, "model_qualified": False,
                  "chat_smoke_requests": 0, "automatic_coding_enabled": False,
                  "production_services_changed": False, "acquisition_sha256": ACQUISITION_SHA,
                  "images": images, "scope": "one constrained smoke, no coding/review quality evaluation"}
        session = isolation.Session(base, work, owner="coder-next-68")
        session.source_guard = lambda: acquisition.guard(base, base / "models")
        try:
            report["active_phase"] = "verify-existing-shards"
            directory = verify_model(base, session.guard)
            report["available_ram_before_start"] = memory_available()
            smoke(session, directory, report)
        except BaseException as error:
            report["error_type"] = type(error).__name__
        finally:
            try:
                session.close()
                report["owned_containers_cleaned"] = True
            except BaseException as error:
                report["owned_containers_cleaned"] = False
                report["cleanup_error_type"] = type(error).__name__
            try:
                session.guard()
            except BaseException as error:
                report["guard_error_type"] = type(error).__name__
            report["passed"] = (report["compatibility_smoke_passed"] is True
                and report["owned_containers_cleaned"] is True
                and not any(k in report for k in ("error_type", "cleanup_error_type", "guard_error_type")))
            (work / "manifest.json").write_text(json.dumps(report, indent=2) + "\n")
            print("Manifest:", work / "manifest.json", flush=True)
            print("Compatibility smoke passed:", report["passed"], flush=True)
            print("Both coding pauses remain required; no production change or model promotion.", flush=True)
        if not report["passed"]:
            raise SystemExit(1)


if __name__ == "__main__":
    def stopped(*_):
        raise InterruptedError("Compatibility smoke interrupted")
    signal.signal(signal.SIGTERM, stopped)
    main()
