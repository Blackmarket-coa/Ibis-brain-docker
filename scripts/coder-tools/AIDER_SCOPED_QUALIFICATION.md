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
