"""Pinned existing Hermes artifact and serial inference for one reference candidate."""
import hashlib
import json
import os
import stat
import subprocess as sp
import time

import qualify_model_tools as isolation

MODEL_SHA = "1736823cf6effea7946a50bf4b39c6fc4878fd2aa2ed460588ca86f70f7e6076"
MODEL_BYTES = 72311393216
ALIAS = "Hermes-Reference-Tools"


def available_memory():
    with open("/proc/meminfo") as source:
        values = {line.split(':', 1)[0]: line.split(':', 1)[1].strip() for line in source}
    value = int(values["MemAvailable"].split()[0]) * 1024
    if value < 128 * 1024**3:
        raise ValueError("Hermes reference requires at least 128 GiB available RAM before startup")
    return value


def model_digest(model, guard):
    if model.is_symlink() or model.resolve(strict=True) != model:
        raise ValueError("Reference model must be the existing regular file")
    fd = os.open(model, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as source:
        initial = os.fstat(source.fileno())
        if not stat.S_ISREG(initial.st_mode) or initial.st_size != MODEL_BYTES:
            raise ValueError("Reference artifact type/size differs")
        digest = hashlib.sha256()
        for block in iter(lambda: source.read(8 * 1024**2), b""):
            guard(); digest.update(block)
        final = os.fstat(source.fileno())
    if ((initial.st_dev, initial.st_ino, initial.st_size, initial.st_mtime_ns, initial.st_ctime_ns)
            != (final.st_dev, final.st_ino, final.st_size, final.st_mtime_ns, final.st_ctime_ns)
            or digest.hexdigest() != MODEL_SHA):
        raise ValueError("Reference weights changed or differ from the pinned publisher digest")
    return digest.hexdigest()


def ready_engine(controller, base):
    session = controller.session
    memory = available_memory()
    model = base / "models/hermes-4_3_36b.gguf"
    print("Verifying existing Hermes digest; no model download", flush=True)
    digest = model_digest(model, session.guard)
    memory = available_memory()
    (controller.work / "reference-model.json").write_text(json.dumps({
        "file": str(model), "bytes": MODEL_BYTES, "sha256": digest,
        "available_ram_before_start": memory, "engine": isolation.ENGINE,
        "memory_limit": 96 * 1024**3, "context": 8192, "cpuset": "0-7,10-17",
        "alias": ALIAS, "generation_budget": 1, "output_tokens": 3072,
        "http_seconds": 7200, "session_seconds": 9000}, indent=2))
    engine = session.create("reference-engine", isolation.ENGINE,
        ["--mount", f"type=bind,src={model},dst=/model.gguf,readonly"],
        ["-m", "/model.gguf", "--alias", ALIAS, "--host", "127.0.0.1", "--port", "8080",
         "-t", "16", "-c", "8192", "-np", "1", "--jinja"],
        memory=96 * 1024**3, cpus=None, mounts={"/model.gguf": (str(model), False)})
    print("Emergency stop: docker stop -t 3", engine, flush=True)
    isolation.docker("start", engine)
    client = session.create("reference-http", isolation.NODE, [], ["sleep", "10800"],
        network="container:" + engine, memory=192 * 1024**2, cpus=1, uid="65534:65534")
    isolation.docker("start", client)
    deadline = time.monotonic() + 480
    while True:
        session.guard()
        if not json.loads(isolation.docker("inspect", engine))[0]["State"]["Running"]:
            raise ValueError("Hermes engine exited; inspect retained log")
        response = sp.run(["docker", "exec", client, "node", "-e", isolation.HTTP, "get"],
                          capture_output=True, timeout=12)
        if response.returncode == 0:
            print("Hermes HTTP ready; one candidate, up to 120 minutes", flush=True)
            return client
        if time.monotonic() > deadline: raise TimeoutError("Hermes readiness deadline exceeded")
        time.sleep(4)


def stop_author(session, client):
    if client not in session.owned: raise ValueError("Cannot stop an unowned HTTP client")
    info = json.loads(isolation.docker("inspect", client))[0]
    network = info["HostConfig"]["NetworkMode"]
    if not network.startswith("container:"): raise ValueError("Author has no private inference namespace")
    engine = network[len("container:"):]
    if engine not in session.owned: raise ValueError("Cannot stop an unowned inference engine")
    for identifier in (engine, client):
        info = json.loads(isolation.docker("inspect", identifier))[0]
        if info["Config"].get("Labels", {}).get("bmc.owner") != session.owner:
            raise ValueError("Author container ownership changed")
    for identifier in (engine, client):
        isolation.docker("stop", "-t", "3", identifier)
        if json.loads(isolation.docker("inspect", identifier))[0]["State"]["Running"]:
            raise ValueError("Author did not stop; reviewer cannot start")
    print("PASS: owned Hermes author stopped before loading Qwen review", flush=True)
