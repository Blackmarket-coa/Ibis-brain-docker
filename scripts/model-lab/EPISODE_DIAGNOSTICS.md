# CODER-82: qualify related diagnostics offline

CODER-81 failed. Exact historical receipt:
`coder-tools/native-coding-episode.da_71p24/manifest.json`, SHA-256
`12a8e1acd68162951774825c9a2c10dfa930bc1042a571bbb958d7cfbc8f8dcd`.
Gateway controls passed and the saved 7/8 starting result reproduced. One accepted candidate
failed module parsing: const pendingsMap and let pendingsMap in the same function. The next
native submission contained byte-identical source and the no-op guard correctly stopped it.
Five model requests, one accepted source, no accepted repair or independent final candidate
verification; cleanup true. Historical active_phase=load-engine was stale. Preserve that
original receipt and every spent marker.

Both native sources hash to
`fbc684271eebc4d17fa77b068cd8d58d0a53511ec45f85ea2dd3c43c44015a94`.
The public tool returned only candidate_runtime_failed. This records both a candidate defect
and insufficient diagnostics, without assuming better feedback would guarantee repair.

## Bundled now, with independent controls

- Parse-only syntax preflight: fixed duplicate_binding or syntax_error category, approved
  filename, bounded line when available and exact source hash. Parse success is not a test pass.
- Explicit trusted phase/turn/submission metadata; preserve the first failure separately
  from cleanup and final guards. No candidate exception text enters the receipt's failure code.
- Explicit unchanged_source rejection with its correct turn/submission.
- Runtime categories from trusted host observations: host deadline, Docker OOMKilled, signal,
  nonzero exit, unavailable observation and clean exit. Exit 137 alone is not proof of OOM;
  clean exit is not proof of passing tests. This stage checks mappings using observation
  fixtures, not live OOM/deadline fault injection.

The worker never links/evaluates candidate code. SourceTextModule detects syntax; on failure,
a bounded Node --check subprocess parses stdin to obtain only its fixed line header. Never
release raw stderr, stacks, error messages, variable names, excerpts, host paths or logs to the
model. Throwing/looping code and fake diagnostic prints do not run. Missing runtime APIs remain
unknown after a valid parse. Host validation rejects oversized/malformed/duplicate/inconsistent
fields and out-of-source lines. No diagnostic grants new authority or extra retries.

Use the existing pinned Node image, pull=never, inspected non-root network-none containers,
read-only approved source/parser mounts, no added capabilities, 256 MiB, one CPU, bounded
heap/parser/host deadlines. Authority and approved-copy checks bracket each parse.

## One offline Fedora qualification

qualify_episode_diagnostics.py binds the exact failed receipt, hash-checks both saved native
responses/runtime evidence, confirms unchanged source and verifies legacy profile hashes.
Six actual parse controls: reference, saved duplicate declaration, unexpected token, throw/loop,
missing API and spoofed logs. No source edit, behavioral candidate run, inference, model read,
new download, installation, owner-service change or production change. Both coding pauses remain.

Use the existing worker lock with new coder-82-once; never reset coder-81-once. Require owned
cleanup and final receipt/source/authority checks. Cleanup/guard errors invalidate root success.
The manifest distinguishes actual parse executions from fixture-only runtime classifications.

The helpers are prepared for later integration. This stage does not change CODER-79's fixed
profile or CODER-81's code/receipt and does not connect diagnostics to a live model. After Fedora
passes, separately bind the new diagnostic profile and test controlled native failure/repair
behavior before spending a new model budget. Coding/reviewer/worker qualification remains open.

## Safe batching

Combine related evidence-only changes when each has independent positive/negative controls,
clear failure attribution and bounded output. Next candidates: explicit schema/budget rejection
codes and current-snapshot approved-file line ranges/diffs. Keep model/sampler changes, broader
write/shell authority, new APIs/dependencies, more retries and acceptance changes separate.
Repository-specific lint/type checks should use that repository's existing pinned toolchain.
No additional agent framework is needed for this bundle.

Local checks use real Node parsing and controlled scanner/container observations. They are not
Fedora Docker or model qualification. See README for the final local count and server outcome.
