"""Freeze real, previously observed native tests for one-module repair grading.

A projection is only a partial control, never an original-module result or
independent red oracle. Preserve original test and dependency bytes. No new
test execution authority, package installation, model-authored test changes
or repository writes.
"""
from . import helper_projection as helper, original_suite as suite
from .draft_publisher import blob_sha
from .fedora import load, read, seal
from .prepared import require
from .scheduler import digest, encode

DIRECTORY = "native-repair-control-v1"
PIN = "native_repair_control_sha256"
NO_WRITES = {"verified_repairs": 0, "github_writes": False, "production_modified": False,
             "deployment_authorized": False, "execution_authorized": False,
             "queue_modified": False, "full_suite": False}


def private_directory(p):
    require(p.is_dir() and p.resolve() == p, "unsafe native control evidence directory")
    return p


def frozen(p, raw):
    if p.exists():
        require(read(p) == raw, "native control evidence changed: " + p.name)
    else:
        seal(p, raw)


def context(ctx):
    # A fixture runner or the legacy base image is not an enrolled runtime.
    return getattr(ctx, "native_state", None) is not None and getattr(ctx, "original_suite_image", None) is not None


def root_for(ctx):
    identity = ctx.head + "-" + digest(ctx.native_harness)[:16] + "-" + ctx.original_suite_image[7:23]
    return ctx.native_state / suite.DIRECTORY / identity, identity


def locked(ctx, root, summary):
    probe = private_directory(root / "runtime")
    def dep_fetch(row):
        return read(probe / ("manifest.json" if row["path"].endswith("/package.json")
                             else row["path"].rsplit("/", 1)[-1]))
    manifest, lock, workspace, versions = suite.inputs(ctx.inventory, dep_fetch)
    data = {"package.json": blob_sha(manifest), "pnpm-lock.yaml": blob_sha(lock),
            suite.WORKSPACE: blob_sha(workspace) if workspace is not None else None,
            "versions": versions,
            "prior_preexecution_deferral_sha256": load(probe / "dependency-inputs.json")["prior_preexecution_deferral_sha256"]}
    require(load(probe / "dependency-inputs.json") == data, "native control locked input identity")
    if summary is not None:
        require(summary["dependency_inputs_sha256"] == digest(read(probe / "dependency-inputs.json"))
                and summary["direct_dependency_versions"] == versions
                and summary["prior_preexecution_deferral_sha256"] == data["prior_preexecution_deferral_sha256"],
                "native control lock binding")
    pack = {"mode": "probe", "versions": {k: versions[k] for k in sorted(suite.REQUIRED)}}
    probe_summary = load(probe / "summary.json")
    require(all(probe_summary.get(k) == v for k,v in {
        **NO_WRITES, "state": "original_suite_runtime_ready", "base_commit": ctx.head,
        "original_suite": True, "original_suite_runtime_ready": True,
        "image": ctx.original_suite_image, "harness_sha256": digest(ctx.native_harness),
        "dependency_inputs_sha256": digest(read(probe / "dependency-inputs.json")),
        "direct_dependency_versions": versions,
        "prior_preexecution_deferral_sha256": data["prior_preexecution_deferral_sha256"]}.items())
        and runner_evidence(ctx, probe, pack)["state"] == "runtime_ready",
        "native control runtime probe")
    return versions


def runner_evidence(ctx, d, pack):
    private_directory(d)
    raw = encode(pack).encode()
    require(read(d / "request-pack.json") == raw and read(d / "test.mjs") == ctx.native_harness
            and load(d / "execution-intent.json") == {
                "sha256": digest(raw), "image": ctx.original_suite_image,
                "harness_sha256": digest(ctx.native_harness)}, "native control runner input binding")
    return suite.validate_receipt(load(d / "receipt.json"), raw, pack)


def projection_evidence(ctx, d, entry, test, source, test_raw):
    analysis = private_directory(d / "analysis")
    request = encode({"entry": entry, "test": test, "source": source.decode()}).encode()
    require(read(d / "projection-request.json") == request and read(analysis / "test.mjs") == ctx.native_extractor
            and load(analysis / "intent.json") == {"A": digest(request), "B": digest(test_raw),
                "extractor_sha256": digest(ctx.native_extractor), "image": ctx.native_parser_image},
            "native control projection input binding")
    receipt = load(analysis / "receipt.json")
    projected = helper.validate_receipt(receipt, request, test_raw, source, entry, test)
    require(projected is not None and read(d / "projected-source.ts") == projected, "native control projected bytes")
    return receipt, projected


def observation(ctx, entry, test, kind, source):
    require(context(ctx) and kind in ("original", "helper"), "native control not enrolled")
    require((entry, test) in suite.candidates(ctx.inventory)[:suite.MAX_SUITES]
            and suite.exact(ctx.inventory[entry], lambda _: source, suite.MAX_FILE) == source,
            "native control source scope")
    root, identity = root_for(ctx)
    key = digest(encode([entry, test]).encode())
    original_dir = root / "suites" / key
    if kind == "original":
        d = private_directory(original_dir)
    else:
        d = private_directory(ctx.native_state / helper.DIRECTORY / (identity + "-" + digest(ctx.native_extractor)[:16]) / key)
    summary = load(d / "summary.json")
    require(all(summary.get(k) == v for k, v in {
        **NO_WRITES, "base_commit": ctx.head, "path": entry, "test_path": test,
        "image": ctx.original_suite_image, "harness_sha256": digest(ctx.native_harness),
        "original_suite": kind == "original", "repository_test_config_used": False}.items()),
        "native control summary binding")
    versions = locked(ctx, root, summary if kind == "original" else None)
    if kind == "original":
        require(summary["state"] in ("original_suite_passed", "original_suite_mismatch")
                and summary["original_suite_preflight_version"] == 2, "native control not observed")
        saved = load(d / "request-pack.json")
        pack = suite.collect(ctx.head, entry, test, ctx.inventory,
                  lambda row: saved["files"][row["path"]]["source"].encode(), versions)
        require(pack == saved and pack["files"][entry]["source"].encode() == source, "native control original closure")
        receipt = runner_evidence(ctx, d, pack)
        require(receipt["state"] in ("suite_passed", "suite_mismatch")
                and summary["state"] == "original_" + receipt["state"]
                and summary["original_suite_checks"] == len(receipt["cases"])
                and summary["original_suite_checks_passed"] == sum(c["passed"] for c in receipt["cases"]),
                "native control original outcome")
        names = []
    else:
        require(summary["state"] == "helper_projection_checks_passed"
                and summary["partial_verification"] is True and summary["helper_projection"] is True
                and summary["extractor_sha256"] == digest(ctx.native_extractor)
                and summary["source_blob"] == ctx.inventory[entry]["sha"]
                and summary["test_blob"] == ctx.inventory[test]["sha"], "native helper control scope")
        rows = helper.candidate_rows(ctx.native_state, ctx.head, ctx.original_suite_image, ctx.native_harness, ctx.inventory)
        require((entry, test, key, summary["prior_original_deferral_sha256"]) in rows,
                "native helper control original deferral binding")
        require(read(d / "original-source.ts") == source, "native helper original bytes")
        test_raw = suite.exact(ctx.inventory[test], lambda _: read(d / "original-test.ts"), suite.MAX_FILE)
        projected_receipt, projected = projection_evidence(ctx, d, entry, test, source, test_raw)
        names = projected_receipt["names"]
        require(summary["projected_exports"] == names and summary["projection_sha256"] == digest(projected),
                "native helper projection binding")
        require(suite.resolve(test, projected_receipt["specifier"], ctx.inventory) == entry,
                "native helper ambiguous import")
        pack = helper.pack(ctx.head, entry, test, projected, test_raw, projected_receipt, versions)
        require(summary["helper_pack_sha256"] == digest(encode(pack).encode()), "native helper pack binding")
        receipt = runner_evidence(ctx, d / "runner", pack)
        require(receipt["state"] == "suite_passed" and len(receipt["cases"]) == summary["helper_projection_checks"]
                == summary["helper_projection_checks_passed"], "native helper control outcome")
    binding = {"kind": kind, "head": ctx.head, "path": entry, "test": test,
               "source_sha256": digest(source), "image": ctx.original_suite_image,
               "harness_sha256": digest(ctx.native_harness),
               "extractor_sha256": digest(ctx.native_extractor) if kind == "helper" else None,
               "summary_sha256": digest(read(d / "summary.json")), "pack_sha256": digest(encode(pack).encode()),
               "receipt_sha256": digest(encode(receipt).encode()), "names": names,
               "baseline_cases": receipt["cases"], "partial_verification": kind == "helper"}
    return binding, pack


def bind(ctx, root, entry, source):
    # Existing plans are never rebound to newly available native evidence.
    marker = root / (DIRECTORY + ".json")
    if marker.exists():
        old = load(marker)
        bound = observation(ctx, entry, old["test"], old["kind"], source)
        require(bound[0] == old, "frozen native control changed")
        return bound, digest(read(marker))
    if not context(ctx) or not entry.startswith(suite.PREFIX):
        return None, None
    base, identity = root_for(ctx)
    pairs = suite.candidates(ctx.inventory)[:suite.MAX_SUITES]
    # A real original mismatch outranks a passing original suite. Projected
    # passes are useful preservation controls only when no original succeeds.
    for kind, wanted in (("original", "original_suite_mismatch"), ("original", "original_suite_passed"),
                         ("helper", "helper_projection_checks_passed")):
        for path, test in pairs:
            if path != entry:
                continue
            key = digest(encode([path, test]).encode())
            d = (base / "suites" / key if kind == "original" else
                 ctx.native_state / helper.DIRECTORY / (identity + "-" + digest(ctx.native_extractor)[:16]) / key)
            if not (d / "summary.json").is_file():
                continue
            state = load(d / "summary.json")["state"]
            if state != wanted:
                continue
            bound = observation(ctx, entry, test, kind, source)
            seal(marker, bound[0])
            return bound, digest(read(marker))
    return None, None


def verified(ctx, root, plan, source):
    pin = plan.get(PIN)
    if pin is None:
        return None
    marker = root / (DIRECTORY + ".json")
    require(digest(read(marker)) == pin, "native control plan pin")
    bound = load(marker)
    live = observation(ctx, plan["path"], bound["test"], bound["kind"], source)
    require(live[0] == bound and bound["head"] == plan["base_commit"], "native control observation changed")
    return live


def evidence(control):
    if control is None:
        return None
    binding, _ = control
    return {"test": binding["test"], "kind": binding["kind"], "partial_verification": binding["partial_verification"],
            "case_count": len(binding["baseline_cases"]),
            "baseline_passed": sum(c["passed"] for c in binding["baseline_cases"]),
            "candidate_must_pass_same_case_ids": True}


def candidate_pack(ctx, control, candidate, d):
    binding, original = control
    entry, test = binding["path"], binding["test"]
    if binding["kind"] == "helper":
        test_raw = original["files"][test]["source"].encode()
        receipt, projected = projection_evidence(ctx, d, entry, test, candidate, test_raw)
        require(receipt["names"] == binding["names"] and receipt["specifier"] in original["files"][test]["imports"],
                "candidate helper export footprint changed")
        return helper.pack(ctx.head, entry, test, projected, test_raw, receipt, original["versions"])
    source = candidate.decode()
    require(0 < len(candidate) <= suite.MAX_FILE, "native candidate size")
    return {**original, "files": {**original["files"], entry: {**original["files"][entry],
                   "source": source, "blob": blob_sha(candidate)}}}


def candidate_verified(ctx, control, candidate, d):
    private_directory(d)
    require(load(d / "binding.json") == {"control_sha256": digest(encode(control[0]).encode()),
           "candidate_sha256": digest(candidate)}, "native candidate binding")
    pack = candidate_pack(ctx, control, candidate, d)
    receipt = runner_evidence(ctx, d / "runner", pack)
    baseline_ids = {c["id"] for c in control[0]["baseline_cases"]}
    require(receipt["state"] == "suite_passed" and {c["id"] for c in receipt["cases"]} == baseline_ids,
            "native repository tests failed, deferred, or changed case identity")
    return {"case_count": len(receipt["cases"]), "passed": sum(c["passed"] for c in receipt["cases"]),
            "kind": control[0]["kind"], "partial_verification": control[0]["partial_verification"]}


def run(ctx, control, candidate, d, check):
    # Only a fresh claimed attempt may execute. Positive settlement checks
    # verify saved receipts; interrupted attempts are never rerun.
    private_directory(d)
    require(not any(d.iterdir()), "uncertain prior native candidate; never repeat")
    check()
    seal(d / "binding.json", {"control_sha256": digest(encode(control[0]).encode()),
                             "candidate_sha256": digest(candidate)})
    binding, original = control
    entry, test = binding["path"], binding["test"]
    if binding["kind"] == "helper":
        test_raw = original["files"][test]["source"].encode()
        request = encode({"entry": entry, "test": test, "source": candidate.decode()}).encode()
        frozen(d / "projection-request.json", request)
        analysis = d / "analysis"; analysis.mkdir(mode=0o700)
        frozen(analysis / "test.mjs", ctx.native_extractor)
        seal(analysis / "intent.json", {"A": digest(request), "B": digest(test_raw),
             "extractor_sha256": digest(ctx.native_extractor), "image": ctx.native_parser_image})
        check()
        receipt = ctx.dependency_reader(analysis, ctx.native_extractor, {"A": request, "B": test_raw})
        check()
        projected = helper.validate_receipt(receipt, request, test_raw, candidate, entry, test)
        seal(analysis / "receipt.json", receipt)
        require(projected is not None, "native candidate projection deferred: " + receipt["reason"])
        frozen(d / "projected-source.ts", projected)
    pack = candidate_pack(ctx, control, candidate, d)
    raw = encode(pack).encode()
    runner = d / "runner"; runner.mkdir(mode=0o700)
    frozen(runner / "test.mjs", ctx.native_harness)
    frozen(runner / "request-pack.json", raw)
    seal(runner / "execution-intent.json", {"sha256": digest(raw), "image": ctx.original_suite_image,
                                           "harness_sha256": digest(ctx.native_harness)})
    check()
    receipt = suite.validate_receipt(ctx.original_suite_test(runner, ctx.native_harness, {"A": raw}), raw, pack)
    check()
    seal(runner / "receipt.json", receipt)
    return candidate_verified(ctx, control, candidate, d)
