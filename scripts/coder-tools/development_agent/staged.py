"""Opt-in trusted owner-to-draft assembly. No automatic service installation.

The separate operator config and source/approval are trusted, not model input.
Call prepare once, tick until terminal, then separately authorize publish.
"""
import contextlib
import fcntl
from pathlib import Path

from .draft_publisher import BASE, blob_sha, leaves
from .fedora import FedoraWaveRunner, read
from .isolated_checks import NodeImageChecks
from .prepared import PreparedWork, MAX_PACK, require, strict_json
from .scheduler import digest
from .supervisor import advance


def verify_source(work, api):
    """Read exact approved FBM main files before any model request."""
    base = work.pack["base_commit"]
    require(api.ref(BASE) == base, "approved source main moved")
    commit = api.commit(base)
    require(commit["sha"] == base, "base commit identity")
    tree = leaves(api, commit["tree"]["sha"])
    for t in work.tasks.values():
        path = t["path"]
        require(path in tree and tree[path][:2] == ("100644","blob"), "regular source file required")
        raw = api.blob(tree[path][2])
        require(blob_sha(raw) == tree[path][2] and raw == t["base"], "source bytes differ from frozen pack")
    require(api.ref(BASE) == base, "approved source main moved")


class StagedDevelopment:
    def __init__(self, work, runner):
        self.work, self.runner = work, runner

    @classmethod
    def fedora(cls, *, owner, base, root, engine, model, pins, running, pack_sha256, run=None):
        # The service hides this entire directory (including trusted tests,
        # reference choices and preflight) from the inference unit.
        directory = Path(root).resolve(strict=True) / "prepared"
        require(directory.resolve() == directory, "private pack path")
        raw = read(directory / "pack.json", MAX_PACK)
        require(digest(raw) == pack_sha256, "pack hash mismatch")
        pack = strict_json(raw)
        checker = NodeImageChecks(directory, pack["image"], pack["harness_sha256"])
        work = PreparedWork(directory, pack_sha256, owner, checker)
        runner = FedoraWaveRunner(base, root, engine, model, pins, running, work.prompt, work.grade, **({"run":run} if run is not None else {}))
        return cls(work, runner)

    @contextlib.contextmanager
    def _lease(self):
        # No nested lease: FedoraWaveRunner itself locks around grading.
        with (self.runner.base / "fbm-coder-19/worker.lock").open("rb") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.runner.guard(initial=True)
            try:
                yield
            finally:
                self.runner.guard()

    def prepare(self, owner_approval, source_api):
        with self._lease():
            verify_source(self.work, source_api)
            evidence = self.work.prepare()
            self.work.register(owner_approval)
            return evidence

    def tick(self):
        request = self.work.pack["request"]
        try:
            self.work._ready(request)
        except Exception:
            # A changed/invalid trusted pack cannot leave an owned active wave
            # running unobserved. The runner will stop only its exact unit.
            try:
                wave = self.work.owner.active_wave(request)
            except ValueError:
                wave = None
            if wave is not None:
                self.runner.cancel(request, wave)
            raise
        # No re-fetch or inference when reconnecting to an already claimed
        # wave. The sealed runner owns delivery and polling.
        return advance(self.work.owner, request, self.runner)

    def publish(self, publication_approval, api):
        with self._lease():
            return self.work.publish(publication_approval, api)
