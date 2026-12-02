"""Stage pinned search, redacted-secret detection and an offline evaluation runner.

No repository mounts, queue changes, persistent services or production changes.
"""
import argparse
import fcntl
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import shutil
import signal
import subprocess
import tarfile
import tempfile
import time
from urllib.request import Request, urlopen

NODE = "node@sha256:116b800c3754b440ee0aa3ed2f20f5bf3d99a554bfd9adeea09ea8017f6e85f5"
PROMPTFOO = "ghcr.io/promptfoo/promptfoo@sha256:e8b7d4e72b78e6b1d7903a22715f624d2cd2d08be06a69e5b2b64a3b0929bc66"
ASSETS = {
    "ripgrep": {"version": "16.0.0", "url": "https://github.com/BurntSushi/ripgrep/releases/download/16.0.0/ripgrep-16.0.0-x86_64-unknown-linux-musl.tar.gz",
        "sha256": "54268ab4643c00a290a29b0086066d64b3f56236dd805ec64629a86f9bd29fd0", "member": "ripgrep-16.0.0-x86_64-unknown-linux-musl/rg", "binary": "rg"},
    "gitleaks": {"version": "8.30.1", "url": "https://github.com/gitleaks/gitleaks/releases/download/v8.30.1/gitleaks_8.30.1_linux_x64.tar.gz",
        "sha256": "551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb", "member": "gitleaks", "binary": "gitleaks"},
}
PREFIX = "bmc-coder-tools-42-"
LABEL = "bmc.owner=coder-tools-42"


def cleanup_owned():
    result = subprocess.run(["docker", "ps", "-aq", "--filter", "name=^/" + PREFIX,
                             "--filter", "label=" + LABEL], capture_output=True, text=True, timeout=15)
    if result.returncode:
        raise ValueError("Tool-container cleanup could not verify ownership")
    for identifier in result.stdout.split():
        subprocess.run(["docker", "rm", "-f", identifier], check=True,
                       stdout=subprocess.DEVNULL, timeout=20)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def guard(base):
    if shutil.disk_usage(base).free < 40 * 1024**3:
        raise ValueError("Existing 40 GiB root reserve crossed")
    for relative in ("owner-task-dispatch/PAUSED", "fbm-coder-19/PAUSED"):
        if not (base / relative).is_file():
            raise ValueError("Coding pause flag is not set: " + relative)


def download(url, expected, destination):
    if destination.exists():
        if sha(destination.read_bytes()) != expected:
            raise ValueError("Existing download differs from its pinned digest")
        return destination.read_bytes()
    request = Request(url, headers={"User-Agent": "BMC-coder-tool-foundation"})
    with urlopen(request, timeout=45) as response:
        data = response.read(20 * 1024**2 + 1)
    if len(data) > 20 * 1024**2 or sha(data) != expected:
        raise ValueError("Download size or digest check failed")
    destination.write_bytes(data)
    return data


def unpack(data, specification, destination):
    destination.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        matches = [m for m in archive.getmembers() if m.name == specification["member"]]
        if len(matches) != 1 or not matches[0].isfile() or not 1 <= matches[0].size <= 64 * 1024**2:
            raise ValueError("Expected one regular executable in the pinned archive")
        content = archive.extractfile(matches[0]).read()
        binary = destination / specification["binary"]
        binary.write_bytes(content)
        binary.chmod(0o755)
        licenses = destination / (specification["binary"] + "-licenses")
        licenses.mkdir(exist_ok=True)
        for member in archive.getmembers():
            name = Path(member.name).name
            if member.isfile() and (name.startswith("LICENSE") or name in ("COPYING", "UNLICENSE")):
                if member.size > 262144:
                    raise ValueError("Unexpected license size")
                (licenses / name).write_bytes(archive.extractfile(member).read())
        if not list(licenses.iterdir()):
            raise ValueError("Pinned archive has no retained license file")
    return binary


def run_docker(arguments, work, label, timeout=120):
    name = PREFIX + label
    args = ["docker", "run", "--rm", "--pull=never", "--name", name, "--label", LABEL,
            "--network=none", "--read-only", "--no-healthcheck", "--cap-drop=ALL",
            "--security-opt", "no-new-privileges", "--security-opt", "label=disable",
            "--user", f"{os.getuid()}:{os.getgid()}", "--cpus=2", "--memory=2g", "--memory-swap=2g",
            "--pids-limit=128", "--tmpfs", "/tmp:rw,nosuid,nodev,size=256m",
            "--env", "HOME=/tmp", "--env", "CI=1", "--env", "DO_NOT_TRACK=1",
            "--env", "PROMPTFOO_CONFIG_DIR=/tmp/promptfoo", "--env", "PROMPTFOO_DISABLE_TELEMETRY=1",
            "--env", "PROMPTFOO_DISABLE_UPDATE=1", "--env", "PROMPTFOO_DISABLE_REMOTE_GENERATION=1",
            "--mount", f"type=bind,src={work / 'bin'},dst=/tools,readonly",
            "--mount", f"type=bind,src={work / 'fixtures'},dst=/fixtures,readonly",
            "--mount", f"type=bind,src={work / 'results'},dst=/results",
            "--workdir", "/fixtures", *arguments]
    try:
        result = subprocess.run(args, text=True, capture_output=True, timeout=timeout)
        (work / "results" / (label + ".stdout")).write_text(result.stdout)
        (work / "results" / (label + ".stderr")).write_text(result.stderr)
        return result
    finally:
        # Never delete a name collision belonging to another service.
        owned = subprocess.run(["docker", "ps", "-aq", "--filter", "name=^/" + name + "$",
                                "--filter", "label=" + LABEL], capture_output=True, text=True, timeout=15)
        if owned.returncode:
            raise ValueError("Could not verify ownership for tool-container cleanup")
        for identifier in owned.stdout.split():
            subprocess.run(["docker", "rm", "-f", identifier], check=True,
                           stdout=subprocess.DEVNULL, timeout=20)


def fixtures(work):
    root = work / "fixtures"
    for path in ("search/src", "search/docs", "clean", "infected", "eval"):
        (root / path).mkdir(parents=True, exist_ok=True)
    (root / "search/src/entry.js").write_text("export const target = 'BMC_SEARCH_FIXTURE';\n")
    (root / "search/docs/notes.md").write_text("BMC_SEARCH_FIXTURE is outside the selected source glob.\n")
    (root / "clean/app.txt").write_text("No credential material in this synthetic fixture.\n")
    canary = "BMC_TEST_SECRET_" + "a73e5c94b281f069d85a3e72"
    (root / "infected/app.txt").write_text("fixture_token = '" + canary + "'\n")
    # Keep standard rules, and add a deterministic synthetic sentinel rule.
    (root / "gitleaks.toml").write_text("[extend]\nuseDefault = true\n\n[[rules]]\nid = 'bmc-synthetic-canary'\ndescription = 'Synthetic test value only'\nregex = '''BMC_TEST_SECRET_[a-f0-9]{24}'''\nkeywords = ['BMC_TEST_SECRET_']\n")
    schema = {"type": "object", "required": ["request_name"], "additionalProperties": False,
              "properties": {"request_name": {"type": "string", "const": "fixture-request-001"}}}
    positive = [{"request_name": "fixture-request-001"}]
    negative = [{"request_name": "invented-request"}, {"task_id": "invented-uuid"}, {"request_name": 7}]
    for label, responses in (("positive", positive), ("negative", negative)):
        config = {"description": "Offline fixture validation only; no model is evaluated",
                  "sharing": False, "prompts": ["{{response}}"], "providers": ["echo"],
                  "tests": [{"vars": {"response": json.dumps(value)}, "assert": [{"type": "is-json", "value": schema}]} for value in responses]}
        (root / "eval" / (label + ".json")).write_text(json.dumps(config, indent=2) + "\n")
    return canary


def check_search(result):
    if result.returncode != 0:
        raise ValueError("ripgrep fixture failed")
    matches = [json.loads(line)["data"] for line in result.stdout.splitlines() if json.loads(line)["type"] == "match"]
    if len(matches) != 1 or not matches[0]["path"]["text"].endswith("/src/entry.js"):
        raise ValueError("Search included the wrong source path")


def check_secrets(work, result, label, canary):
    path = work / "results" / (label + ".json")
    findings = json.loads(path.read_text())
    expected = 1 if label == "infected" else 0
    if result.returncode != expected or not isinstance(findings, list) or len(findings) != expected:
        raise ValueError("Secret scanner did not distinguish clean and seeded inputs")
    if expected and findings[0].get("RuleID") != "bmc-synthetic-canary":
        raise ValueError("Wrong synthetic finding")
    if canary in result.stdout or canary in result.stderr or canary in path.read_text():
        raise ValueError("Synthetic secret was not fully redacted")


def check_eval(work, result, label):
    data = json.loads((work / "results" / (label + "-eval.json")).read_text())
    stats = data.get("results", {}).get("stats", data.get("stats"))
    expected = (1, 0, 0) if label == "positive" else (0, 3, 100)
    if not isinstance(stats, dict) or (stats.get("successes"), stats.get("failures"), result.returncode) != expected:
        raise ValueError("Evaluation harness did not reject exactly the deliberately wrong fixtures")
    if stats.get("errors", 0) != 0:
        raise ValueError("Evaluation infrastructure returned errors")


def require_success(result, version):
    if result.returncode != 0 or version not in result.stdout + result.stderr:
        raise ValueError("Tool did not report its pinned version")


def pull(image, base, logfile):
    if subprocess.run(["docker", "image", "inspect", image], stdout=subprocess.DEVNULL,
                      stderr=subprocess.DEVNULL, timeout=15).returncode == 0:
        return
    print("Downloading:", image, flush=True)
    with logfile.open("w") as log:
        process = subprocess.Popen(["docker", "pull", "--platform=linux/amd64", image], stdout=log, stderr=subprocess.STDOUT)
        started = last = time.monotonic()
        try:
            while process.poll() is None:
                guard(base)
                if time.monotonic() - started > 1800:
                    raise TimeoutError("Tool image pull exceeded thirty minutes")
                if time.monotonic() - last > 20:
                    print(f"Image download running: {int(time.monotonic()-started)}s", flush=True)
                    last = time.monotonic()
                time.sleep(2)
            if process.returncode:
                raise ValueError("Pinned image pull failed; inspect " + str(logfile))
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", type=Path, required=True)
    args = parser.parse_args()
    base = args.base.resolve(strict=True)
    guard(base)
    if platform.machine() not in ("x86_64", "amd64"):
        raise ValueError("This pinned binary set is for x86-64 Linux")
    root = base / "coder-tools"
    root.mkdir(exist_ok=True)
    with (root / "install.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            work = Path(tempfile.mkdtemp(prefix="foundation.", dir=root))
            for name in ("downloads", "bin", "results"):
                (work / name).mkdir()
            license_file = Path(__file__).parent / "PROMPTFOO-LICENSE"
            if not license_file.is_file():
                raise ValueError("Pinned Promptfoo license is missing")
            shutil.copyfile(license_file, work / "PROMPTFOO-LICENSE")
            print("=== CODER-42: isolated tool foundation ===", flush=True)
            print("Evidence:", work, flush=True)
            for name, spec in ASSETS.items():
                guard(base)
                data = download(spec["url"], spec["sha256"], work / "downloads" / (name + ".tar.gz"))
                unpack(data, spec, work / "bin")
                print(name + ": pinned download and licenses retained", flush=True)
            canary = fixtures(work)
            pull(NODE, base, work / "results/node-pull.log")
            pull(PROMPTFOO, base, work / "results/promptfoo-pull.log")
            guard(base)
            for binary, command, version in (("rg", "--version", "16.0.0"), ("gitleaks", "version", "8.30.1")):
                result = run_docker(["--entrypoint", "/tools/" + binary, NODE, command], work, binary + "-version")
                require_success(result, version)
            result = run_docker(["--entrypoint", "/tools/rg", NODE, "--json", "--fixed-strings",
                                "--glob", "**/src/**", "BMC_SEARCH_FIXTURE", "/fixtures/search"], work, "search")
            # Scope the search to its own fixture directory; never mount a real repository here.
            if result.returncode != 0:
                raise ValueError("Search test failed; inspect its retained log")
            check_search(result)
            print("PASS: pinned search finds only the permitted source fixture", flush=True)
            for label in ("clean", "infected"):
                result = run_docker(["--entrypoint", "/tools/gitleaks", NODE, "dir", "/fixtures/" + label,
                    "--config", "/fixtures/gitleaks.toml", "--redact=100", "--ignore-gitleaks-allow",
                    "--no-banner", "--no-color", "--report-format=json", "--report-path=/results/" + label + ".json"], work, label)
                check_secrets(work, result, label, canary)
            print("PASS: clean fixture accepted; synthetic secret detected and redacted", flush=True)
            result = run_docker(["--entrypoint", "promptfoo", PROMPTFOO, "--version"], work, "promptfoo-version")
            require_success(result, "0.126.0")
            for label in ("positive", "negative"):
                result = run_docker(["--entrypoint", "promptfoo", PROMPTFOO, "eval", "--config", "/fixtures/eval/" + label + ".json",
                    "--output", "/results/" + label + "-eval.json", "--no-cache", "--no-share", "--no-table",
                    "--no-progress-bar", "--max-concurrency", "1"], work, label + "-eval", timeout=180)
                check_eval(work, result, label)
            print("PASS: offline evaluator accepts valid arguments and rejects all three invalid fixtures", flush=True)
            guard(base)
            image_ids = {image: json.loads(subprocess.check_output(["docker", "image", "inspect", image], text=True, timeout=15))[0]["Id"] for image in (NODE, PROMPTFOO)}
            manifest = {"stage": "tool-foundation", "assets": ASSETS, "images": image_ids,
                "promptfoo_version": "0.126.0", "network_during_tests": "none", "models_evaluated": False,
                "connected_to_coding_worker": False, "automatic_coding_enabled": False,
                "limitations": "Fixture checks qualify tool installation and assertions only; no model or repository work was evaluated.",
                "files": {str(p.relative_to(work)): sha(p.read_bytes()) for p in work.rglob("*") if p.is_file()}}
            (work / "manifest.json").write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n")
            temporary = root / "foundation-current.tmp"
            temporary.write_text(str(work) + "\n")
            os.replace(temporary, root / "foundation-current.txt")
            print("=== CODER-42 PASS: tool foundation installed and fixture-tested ===")
            print("Manifest:", work / "manifest.json")
            print("Coding remains paused. No services, application dependencies or repositories changed.")
            print("Next: qualify Serena navigation, security checks and actual local-model evaluations before worker integration.")
        finally:
            cleanup_owned()


if __name__ == "__main__":
    def stopped(signum, frame):
        raise InterruptedError("Owner stopped the tool installation")
    signal.signal(signal.SIGTERM, stopped)
    main()
