"""Build a separate pinned Serena environment and qualify offline navigation."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import platform
import shutil
import signal
import subprocess as sp
import tempfile
import time
import zipfile

import install_foundation as foundation

PYTHON_IMAGE = "python@sha256:f0fa218d5b06f9b9235024fa061cde2cb141f726de52134471053d2d9b5324a3"
NODE_IMAGE = "node@sha256:873f586f3794f52281bd039bf02c048a0be08fde619338f9941bad1eb6b34530"
WHEELS = (
    {"name": "serena_agent-2.1.0-py3-none-any.whl", "version": "2.1.0",
     "url": "https://files.pythonhosted.org/packages/6f/95/0905a379bcde1d307b05627a2ff4ccabf18b98af3ed25da4a800c01fbd52/serena_agent-2.1.0-py3-none-any.whl",
     "sha256": "cc6ae542c39b4de5d98cdf35a4ceb0b551f316c5f22e9d0f0b0c5f35d6b95d87"},
    {"name": "uv-0.13.12-py3-none-manylinux2014_x86_64.manylinux_2_17_x86_64.whl", "version": "0.13.12",
     "url": "https://files.pythonhosted.org/packages/a7/96/b45e5b4fe983d24d331b0466184ac7047d2498e666731606322408f5cf09/uv-0.13.12-py3-none-manylinux2014_x86_64.manylinux_2_17_x86_64.whl",
     "sha256": "b474962e22ab0a1ee00921698763df427e944c166e27b0699c7f87db4dc80f7a"},
)
PREFIX = "bmc-coder-serena-43-"
LABEL = "bmc.owner=coder-serena-43"


def docker(*args, timeout=30):
    return sp.check_output(["docker", *args], text=True, timeout=timeout)


def cleanup():
    ids = docker("ps", "-aq", "--filter", "name=^/" + PREFIX, "--filter", "label=" + LABEL).split()
    for identifier in ids:
        sp.run(["docker", "rm", "-f", identifier], check=True, stdout=sp.DEVNULL, timeout=30)


def watch(command, log_path, base, label, timeout):
    print(label + "...", flush=True)
    with log_path.open("w") as log:
        process = sp.Popen(command, stdout=log, stderr=sp.STDOUT)
        started = last = time.monotonic()
        try:
            while process.poll() is None:
                foundation.guard(base)
                if time.monotonic() - started > timeout:
                    raise TimeoutError(label + " exceeded its deadline; log: " + str(log_path))
                if time.monotonic() - last > 20:
                    print(label + f": {int(time.monotonic()-started)}s", flush=True)
                    last = time.monotonic()
                time.sleep(2)
            if process.returncode:
                raise ValueError(label + " failed; inspect " + str(log_path))
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=20)
                except sp.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)


def verify_container(info, work):
    host = info["HostConfig"]
    if (host["NetworkMode"] != "none" or not host["ReadonlyRootfs"]
            or host["Memory"] != 2 * 1024**3 or host["MemorySwap"] != host["Memory"]
            or host["NanoCpus"] != 2 * 10**9 or host["PidsLimit"] != 256
            or "ALL" not in (host["CapDrop"] or []) or host.get("PortBindings")
            or not any(v.startswith("no-new-privileges") for v in (host.get("SecurityOpt") or []))
            or info["Config"]["User"] != f"{os.getuid()}:{os.getgid()}"):
        raise ValueError("Navigation container isolation differs from the requested profile")
    mounts = {v["Destination"]: (v["Source"], v["RW"]) for v in info["Mounts"] if v["Type"] == "bind"}
    expected = {"/state": (str(work / "state"), True), "/results": (str(work / "results"), True)}
    if mounts != expected:
        raise ValueError("Unexpected navigation mount; no repository or production mount is permitted")
    if info["Config"].get("Healthcheck", {}).get("Test") != ["NONE"]:
        raise ValueError("Unexpected inherited server health check")


def run_fixture(image, work, base, label, command):
    name = PREFIX + label
    arguments = ["create", "--name", name, "--label", LABEL, "--pull=never",
        "--network=none", "--read-only", "--no-healthcheck", "--cap-drop=ALL",
        "--security-opt", "no-new-privileges", "--security-opt", "label=disable",
        "--user", f"{os.getuid()}:{os.getgid()}", "--cpus=2", "--memory=2g", "--memory-swap=2g",
        "--pids-limit=256", "--tmpfs", "/tmp:rw,nosuid,nodev,size=128m",
        "--mount", f"type=bind,src={work / 'state'},dst=/state",
        "--mount", f"type=bind,src={work / 'results'},dst=/results",
        "--env", "SERENA_USAGE_REPORTING=false", "--env", "UV_OFFLINE=1",
        "--env", "UV_PYTHON_DOWNLOADS=never", "--env", "NPM_CONFIG_OFFLINE=true",
        image, *command]
    identifier = docker(*arguments).strip()
    info = json.loads(docker("inspect", identifier))[0]
    verify_container(info, work)
    receipt = {"network": info["HostConfig"]["NetworkMode"], "readonly": info["HostConfig"]["ReadonlyRootfs"],
               "memory": info["HostConfig"]["Memory"], "user": info["Config"]["User"],
               "mounts": [{k: v[k] for k in ("Destination", "Source", "RW")} for v in info["Mounts"]],
               "image": info["Image"], "usage_reporting": "false"}
    (work / "results" / (label + "-isolation.json")).write_text(json.dumps(receipt, indent=2) + "\n")
    watch(["docker", "start", "--attach", identifier], work / "results" / (label + ".log"), base, label, timeout=300)
    state = json.loads(docker("inspect", identifier))[0]["State"]
    if state["ExitCode"] != 0 or state.get("OOMKilled"):
        raise ValueError("Navigation container exited unsuccessfully")
    docker("rm", identifier)


def verify_receipt(path):
    from serena_probe import SOURCES, TOOLS
    result = json.loads(path.read_text())
    if result.get("serena") != "2.1.0" or result.get("models_evaluated") is not False or result.get("worker_connected") is not False:
        raise ValueError("Unexpected navigation qualification identity or scope")
    if result.get("runtime") != {"required_python": "3.13", "resolved_python": [3, 13], "managed_downloads": False}:
        raise ValueError("Missing or incompatible offline language-server Python receipt")
    projects = result.get("projects", [])
    if len(projects) != 2 or {v.get("language") for v in projects} != set(SOURCES):
        raise ValueError("Both Python and TypeScript qualification results are required")
    for project in projects:
        expected = {p: foundation.sha(data.encode()) for p, data in SOURCES[project["language"]].items()}
        if (project.get("source_hashes") != expected or project.get("source_unchanged") is not True
                or project.get("rejections") != 6 or set(project.get("tools", [])) != TOOLS):
            raise ValueError("Navigation receipt did not establish the required fixture checks")
    return result


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", type=Path, required=True)
    args = parser.parse_args()
    base = args.base.resolve(strict=True)
    foundation.guard(base)
    if platform.machine() != "x86_64":
        raise ValueError("This selected environment is for Linux x86-64")
    pointer = base / "coder-tools/foundation-current.txt"
    previous = Path(pointer.read_text().strip()).resolve(strict=True)
    if not previous.is_relative_to((base / "coder-tools").resolve()):
        raise ValueError("Foundation pointer is outside the approved tool directory")
    prior = json.loads((previous / "manifest.json").read_text())
    if prior.get("stage") != "tool-foundation" or prior.get("models_evaluated") is not False:
        raise ValueError("Expected the verified CODER-42 foundation receipt")
    root = base / "coder-tools"
    scripts = Path(__file__).resolve().parent
    with (root / "serena-install.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            work = Path(tempfile.mkdtemp(prefix="serena.", dir=root))
            context = work / "context"
            for directory in (context / "wheels", work / "results", work / "state", work / "licenses"):
                directory.mkdir(parents=True, exist_ok=True)
            print("=== CODER-43: isolated Serena navigation qualification ===", flush=True)
            print("Evidence:", work, flush=True)
            for name in ("Dockerfile.serena", "requirements-serena.txt", "serena_probe.py", "serena_runtime.py"):
                shutil.copyfile(scripts / name, context / name)
            for asset in WHEELS:
                foundation.guard(base)
                path = context / "wheels" / asset["name"]
                foundation.download(asset["url"], asset["sha256"], path)
                with zipfile.ZipFile(path) as wheel:
                    for name in wheel.namelist():
                        if "license" in name.lower() or Path(name).name in ("COPYING", "NOTICE"):
                            if name.endswith("/"):
                                continue
                            data = wheel.read(name)
                            if len(data) > 2 * 1024**2:
                                raise ValueError("Unexpected wheel license size")
                            (work / "licenses" / name.replace("/", "_")).write_bytes(data)
            foundation.pull(NODE_IMAGE, base, work / "results/node-pull.log")
            foundation.pull(PYTHON_IMAGE, base, work / "results/python-pull.log")
            image_tag = "bmc-serena-qualification:" + work.name.replace(".", "-")
            buildx = sp.run(["docker", "buildx", "version"], capture_output=True, timeout=20).returncode == 0
            builder = ["docker", "buildx", "build", "--load", "--progress=plain"] if buildx else ["docker", "build"]
            watch([*builder, "--platform=linux/amd64", "--pull=false", "--label", LABEL,
                   "--memory=4g", "--memory-swap=4g", "--cpu-period=100000", "--cpu-quota=200000",
                   "--iidfile", str(work / "image-id.txt"), "-t", image_tag,
                   "-f", str(context / "Dockerfile.serena"), str(context)],
                  work / "results/build.log", base, "Building isolated Serena environment", timeout=1800)
            image = (work / "image-id.txt").read_text().strip()
            if not image.startswith("sha256:") or len(image) != 71:
                raise ValueError("Build did not return an immutable image identity")
            seed = ("import shutil; shutil.copytree('/opt/serena-seed','/state',dirs_exist_ok=True,symlinks=True); "
                    "shutil.copytree('/receipts','/results/dependency-receipts',dirs_exist_ok=True); print('Seeded prefetched language servers')")
            run_fixture(image, work, base, "seed", ["-c", seed])
            for label in ("cold", "restart"):
                run_fixture(image, work, base, label, ["/input/serena_probe.py", "--work", "/results/" + label])
                verify_receipt(work / "results" / label / "navigation-receipt.json")
                print("PASS:", label, "offline Python/TypeScript navigation and scope checks", flush=True)
            foundation.guard(base)
            manifest = {"stage": "serena-navigation-fixtures", "image": image, "image_tag": image_tag,
                "base_images": [PYTHON_IMAGE, NODE_IMAGE], "wheel_assets": WHEELS,
                "worker_connected": False, "models_evaluated": False, "automatic_coding_enabled": False,
                "files": {str(p.relative_to(work)): foundation.sha(p.read_bytes()) for p in work.rglob("*")
                          if p.is_file() and not p.is_symlink() and not p.is_relative_to(work / "state")}}
            (work / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
            temporary = root / "serena-current.tmp"
            temporary.write_text(str(work) + "\n")
            os.replace(temporary, root / "serena-current.txt")
            print("=== CODER-43 PASS: Serena navigation qualified on synthetic fixtures ===", flush=True)
            print("Manifest:", work / "manifest.json")
            print("Coding remains paused. No production repositories, services or dependencies changed.")
            print("Model tool selection and difficult repository tasks still require separate evaluation.")
        finally:
            cleanup()


if __name__ == "__main__":
    def stopped(signum, frame):
        raise InterruptedError("Owner stopped Serena qualification")
    signal.signal(signal.SIGTERM, stopped)
    main()
