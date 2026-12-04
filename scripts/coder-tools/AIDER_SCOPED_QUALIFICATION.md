# Align Aider context and filesystem scope — CODER-55 (offline)

CODER-54 stopped before candidate behavior grading: the identity response addressed three files, but no source changed. Docker mounted only keys writable; the harness nevertheless passed all three files as editable Aider context. That integration mistake is distinct from the model's incorrect tuple-key reasoning. Preserve the failed attempt and its fixed budget. This step qualifies the corrected component without another generation.

## Correction

The adapter passes exactly the selected file in Aider's `fnames` and the remaining files in `read_only_fnames`. Its CLI receives the same single filename used by Docker's writable mount. Before Aider applies any block, the transport parses the entire raw response without filename correction and rejects any excluded path or shell block, even when a valid allowed block appears first. The adapter also records actual changed files when rejection occurs. Existing default three-file edits retain their scope and application-error checks.

## Combined offline acceptance

Reuse the owner-attested CODER-50 tool receipt and existing image `sha256:acbbed09f6f3273c9d9e264740e09b101125c4d70fa1ae01f6aebf9d64f2802e`. No Docker pull/build, model-weight access, model HTTP calls or dependency installation occurs. Both coding pauses, uid/gid 1001:1001, shared worker lock and 40 GiB reserve are required. Containers use network none, read-only root, 2 CPUs, 2 GiB/no swap, dropped capabilities and inspected mounts. Only synthetic fixture files and owned output are used.

| Fixture | Expected completed | Expected source |
| --- | --- | --- |
| positive | true | Known keys edit applied |
| outside | false | Unchanged; unknown filename rejected |
| shell | false | Unchanged; shell rejected |
| multi | true | Both declared permitted edits applied |
| partial | false | First edit retained, unmatched block/application failure recorded |
| scoped-positive | true | Only keys edit applied; other files read-only context |
| scoped-reject | false | All files unchanged; valid keys block followed by excluded inventory block rejected before application |

The host independently compares every resulting file and verifies expected receipt status. A separate trusted Node container writes the selected file's existing bytes and attempts a write to the excluded inventory file. Success requires the selected write to work, the other write to fail with EROFS and all source bytes to remain unchanged. This kernel test deliberately runs outside Aider's declaration gate; it does not require a model or infer kernel rejection from Aider metadata.

Actual-package local tests additionally inspect Aider's saved request messages: only the selected definition appears in editable context and the other definitions appear in read-only context. A fuzzy retargeting attempt cannot edit a read-only file. All 127 local tests pass with the pinned package; plain host preflight passes 115 and skips 12 package tests. Fedora container acceptance remains pending.

## Execution and evidence

```bash
python3 -B -m unittest discover -s scripts/coder-tools -p 'test_*.py' -q
python3 -B -u scripts/coder-tools/qualify_aider_scopes.py \
  --base "$HOME/llm-benchmark.r4fQz399" \
  --tool-receipt "$HOME/llm-benchmark.r4fQz399/coder-tools/aider-adapter.6b8dgez6/tool-receipt.json"
```

Use the separate persistent unit `bmc-coder-scope-55.service`. Evidence is under `coder-tools/aider-scoped-application.*/manifest.json`: seven host/adapter receipts, exact adapter/image binding, transport/artifact hashes, independent kernel proof and owned cleanup. A pass must retain `models_evaluated=false`, `worker_connected=false` and `automatic_coding_enabled=false`. The revised source hash requires this new receipt; historical CODER-53 acceptance remains valid only for its original source. Do not rebuild the already qualified image or overwrite old evidence.

A component pass does not qualify either model or enable production coding. This isolated checkout does not upgrade active Ibis services, dispatchers or application repositories. Further model trials and CK-16/19 remain open.

## CODER-55 first Fedora run and offline retry

At commit `2265951ec2daaa428ea4882b5510f9848f45418a`, Fedora logged successful positive, outside, shell, multi, partial and scoped-positive cases, then exited before reporting scoped-reject. Evidence remains `coder-tools/aider-scoped-application.bi4xpt1l/manifest.json`. The independent kernel probe has no reported result. Keep this attempt failed; the journal alone does not establish its exact saved exception or cleanup status.

A local reproduction with the actual pinned Aider package exposed a host-driver bug: the negative fixture correctly rejected an excluded inventory declaration, recorded it and changed no source, but the host's final declaration guard rejected that expected denial as though it were a successful out-of-scope edit. The correction permits only this exact synthetic negative case with completion false, models not evaluated, the expected denied/raw paths, consistent application paths and no changed bytes. The host hashes all source files itself; excluded writes and inconsistent changed-file claims still fail. Failed actual-model edits remain rejected. The adapter, image, contract, oracle and candidate thresholds are unchanged.

The retry must first inspect the prior saved error and proceed only if it is `Adapter addressed a file outside its stage scope`, models were not evaluated, cleanup passed and six fixtures were recorded. If those checks disagree, stop and inspect the actual exception rather than running another attempt. Use a fresh checkout and `bmc-coder-scope-55r.service` for the same seven offline cases and kernel probe. Preserve both attempt directories; there is no model budget extension or inference. Failed jobs now print the saved error in their journal as well as the manifest path.

All 130 local checks pass with the pinned package; plain host Python passes 115 and skips 15 package-specific checks. The new driver-level regression replays actual Aider request/response artifacts through host validation with only Docker process/inspection mocked. It catches the old guard's false rejection and verifies that real source tampering, forged claims, missing denial evidence, hidden declarations and author failures remain rejected. This is local integration evidence; the corrected Fedora container outcome remains pending.

## Fedora retry completed

The owner supplied both successful CODER-55R journals at `9bb136ce8f56a165693e2a42dc7f5a57fcc9e453`. All seven fixtures and the independent kernel write-scope proof passed in both `aider-scoped-application.wi80wcne` and `aider-scoped-application.j_8yo95e`. The preceding failed receipt confirmed the diagnosed error, models not evaluated and cleanup complete. Reuse the latest successful manifest, preserving all three attempts. No further offline qualification is needed while the exact source/image/artifacts remain valid. [CODER-56](QUALIFIED_STAGES.md) prepares a separate fixed-budget model trial using that qualified receipt; its model outcome is pending and workers stay paused.
