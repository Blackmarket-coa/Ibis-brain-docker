# CODER-71: correct context release without changing the planned model request

## Confirmed launcher failure

Owner supplied CODER-70 receipt
`coder-tools/next-structured.4uo4uban/manifest.json`, SHA-256
`a7e0a6aeff139d99b976f36bf7e64bc9780138c1ce008b39dd4f7cc891192511`:
passed=false, active_phase=author, models_evaluated=false,
author_generations_started=1, owned_containers_cleaned=true, error_type=ValueError,
no cleanup/guard error and no model response. The author counter means the author phase
was entered; it does not prove an API call occurred.

The launcher encoded the complete request as one 4802-character JSON line and tried to
release that as source text. The unchanged source reader rejects lines longer than 2000
characters. A local reproduction of the exact packet raises
`ValueError: Approved source is not bounded text`. Source reading rejects before the secret
scan, engine load or model request. This is a launcher integration failure, not another
incorrect model answer. Earlier unit tests checked packet size and transport but missed
this real gate boundary. Preserve the failed source, receipt and `coder-70-once` marker.

## Correction

`evaluate_released_next.py` is a separate entry point. It reuses CODER-70's exact packet,
sampler and generator functions. It scans the complete original source files and each
complete message as ordinary text under the same SourceGate, including secret/version checks.
It reads the messages from the verified cache, checks current authority again, and only then
serializes the API envelope. The resulting bytes must equal the original planned packet;
otherwise generation is blocked. No splitting/truncation, whitespace normalization, larger
limits or scanner bypass is introduced. Raw original source is scanned before its encoded
representation inside the prompt as well.

The two message texts have longest lines of 257 and 1144 characters. The 4802-byte serialized
API envelope remains within the existing transport budget; it is transport encoding of the
released texts and trusted fixed schema/settings, not a new source asset to pass through the
source-line validator. Source and candidate code still have the original 2000-character line
limit, 65536-byte source-file limit and original candidate checks.

Bind the exact failed receipt, stored serialized packet hash and bytes, and reproduce the
old line-limit rejection before proceeding. Require absence of an old author request,
response and engine-isolation artifact to confirm the recorded failure was before generation.
The original CODER-70 code is retained unchanged for reproduction. The new entry point keeps
the engine transaction identical apart from its experiment label and has a new
`coder-tools/coder-71-once` marker. No old attempt is reset.

## Unchanged experiment

The public contract, baseline files, sampler (temperature 1.0/top_p 0.95/top_k 40 plus the
same explicit neutral extra filters), seed 1, complete-file JSON schema, 8192 context,
3072-token cap, immutable engine/images/weights and 16-core allocation are unchanged from
the CODER-70 plan. No model output, failed candidate, feedback, private test input or reference
solution is fed into the new prompt. This is the first actual model attempt of that planned
configuration if generation is reached; CODER-70 made none.

Use the same original baseline/reference/mutation controls, both bound ten-group sequences
and expanded identity audit. One completion, no repair/reviewer/seed sweep/fallback. Require
owned cleanup and final receipt/source/disk/pause guards. Both pauses, worker lock, 40 GiB
reserve plus 6 GiB headroom, 128 GiB available RAM before the 96 GiB engine, read-only model
mount, private network namespace and no published ports remain required. No downloads,
packages, paid API, weight changes, worker enablement or production/assistant changes.

A pass remains a known-task configuration result awaiting maintainer review, not unseen-task,
reviewer or broad coding qualification. A failed prerequisite stops the budget.

## Regression coverage

The combined local lab suite has 56 tests (8 new). The new tests use the **actual SourceGate**
and file reader to reproduce the original rejection before scanning, then accept the complete
message/original-source release and reconstruct byte-identical API JSON. The scanner is a
controlled offline fixture in unit tests; Fedora uses the existing qualified real Gitleaks
integration. Secret findings, changed cache, source withdrawal and oversized source lines
still block release. Tests also bind the exact failed-packet evidence, confirm no later model
phase, preserve the spent marker and assert the old sampler/schema/generator and engine
transaction remain unchanged. Existing transport/behavior/cleanup controls are retained.

```bash
python3 -B -m unittest discover -s scripts/model-lab -p 'test_*.py' -q
python3 -B -u scripts/model-lab/evaluate_released_next.py --base "$HOME/llm-benchmark.r4fQz399"
```

Use the bounded user systemd service. CODER-71 has not run on Fedora during this preparation.
All repository changes remain outside existing hosted workflow paths; no paid CI is requested
and no hosted CI result is claimed. Keep both pauses and CK-15/16/19 open.
