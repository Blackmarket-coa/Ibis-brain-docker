# Fresh vendor CSV-parser trial — CODER-59

This is a new synthetic task within this evaluation sequence, not another repair of the disclosed identity example and not a production-repository change. CODER-58 confirmed the saved identity patch was wrong despite the original fixed-case pass. Preserve that evidence and all prior attempt markers. A CSV pass cannot erase it or qualify a broad worker.

## Task and qualified editor reuse

Implement the declared single-record CSV contract for `parseRecord(text, delimiter=',')`. The public specification covers allowed delimiter types/defaults, empty input, quoted empty fields, doubled quotes, embedded quoted CR/LF, literal backslashes, exact Unicode/whitespace preservation, invalid quoting and fresh independent result arrays. It does not silently substitute the more lenient malformed-input behavior of a library parser.

The qualified transport retains its existing three filenames: `keys.mjs` holds the new parser, `inventory.mjs` provides a read-only delimiter predicate, and `reservations.mjs` is a read-only consumer. Only keys is editable in Aider and Docker. Filenames are transport identifiers, not evidence that this code came from an application repository. The adapter, driver, write scope, image and legacy benchmark/oracle remain unchanged; revalidate and reuse CODER-55R's exact seven-case receipt rather than repeat installation or tool qualification.

## Independent verification before model work

The host uses Python's standard-library CSV reader on valid records, and its writer creates records from known field arrays. This oracle differs from the JavaScript reference's explicit state machine. Fixed malformed-input cases assert the stricter public grammar independently; the native CSV reader is not treated as authoritative for inputs that it accepts more leniently than the specification.

Generate and save 80 development and 80 holdout records before model startup, using distinct bounded random seeds. Prefixes and input hashes guarantee no overlap among those generated valid inputs. Fixed grammar and negative controls intentionally repeat across splits; they are reported as repeated controls, not disguised as new cases. Preserve UTF-16 string semantics when producing expected Unicode values. Freeze the task, verifier and protocol worker through `csv-pins.json`, and hash-check the saved datasets throughout the trial.

Seven host groups check basic fields, quoting, delimiters, validation, Unicode/whitespace, generated round trips and result-array independence. Invalid outputs, crashes or incomplete reports cannot become an ordinary passed test or feedback repair. Execute baseline failure, reference development/holdout success and two sentinel mutation failures (lossy trimming and incorrect quote-boundary handling) in isolated runtimes before loading Qwen. Local tests also reject empty-record, delimiter-validation, Unicode-normalization and cached-result mutations, while allowing correctly frozen fresh arrays.

Host cases, oracle/reference code and datasets are never mounted into model/candidate containers or included in author prompts. Development repair feedback contains only failed group names and static public-contract requirements, never concrete inputs, expected values, witness data, seeds or verifier source. Both author prompts and fresh review inputs pass the existing version/secret gate as bounded plaintext; JSON datasets use artifact hashing rather than source-line bounds.

## Fixed workflow and interpretation

Allow one initial author completion and at most one feedback repair after a valid applied candidate fails complete development checks. Record first-attempt development success and repair use separately. A no-op, scope/application/protocol failure stops without another completion. If development succeeds, run the held-out generated records plus repeated controls. A holdout failure never triggers another repair, even when one author slot was unused.

Allow at most one fresh schema-constrained review using the same Qwen weights, with no author history, test feedback, scores, seeds or datasets. Check its source quote and structure; that does not prove the explanation is true. Approval cannot override failed tests. Final pass requires all seven development groups, all seven holdout groups, review approval, model evidence, normal runtimes, owned cleanup and guards. A repair-assisted pass is not first-attempt success. One synthetic task is not repository, repeated-run or general coder acceptance; CK-15/16/19 remain open.

Atomically create `coder-tools/coder-59-once` under the shared lock before the trial; retain it after all outcomes. A second invocation cannot create another attempt. Existing Qwen Q8_0 weights, the explicit publisher-style sampler, 16 physical cores, 48 GiB/no swap, 8192 context and 3072 output tokens per author remain fixed. Review uses temperature 0, a strict JSON schema and 1024 output tokens. The existing ten-minute request and 45-minute comparison limits remain; the outer persistent unit allows 65 minutes.

Candidate code runs only in inspected non-root, network-none, read-only-root Node containers at 2 CPUs/512 MiB/no swap with candidate and protocol worker mounted read-only. Docker is the boundary; the VM alone is not a sandbox. Both coding pauses, reserve/source/secret checks and owned cleanup remain required. No model/image downloads/builds, dependencies, active-worker upgrade, application push or deployment occur.

## Execute once

Use pinned unit `bmc-coder-fresh-csv-59.service`:

```bash
python3 -B -u scripts/coder-tools/qualify_fresh_csv.py \
  --base "$HOME/llm-benchmark.r4fQz399" \
  --tool-receipt "$HOME/llm-benchmark.r4fQz399/coder-tools/aider-adapter.6b8dgez6/tool-receipt.json" \
  --application-receipt "$HOME/llm-benchmark.r4fQz399/coder-tools/aider-scoped-application.j_8yo95e/manifest.json" \
  --prior-receipt "$HOME/llm-benchmark.r4fQz399/coder-tools/adversarial-model-tools.twxbspgf/manifest.json" \
  --audit-receipt "$HOME/llm-benchmark.r4fQz399/coder-tools/identity-audit.5od4iaeb/manifest.json"
```

Evidence is `coder-tools/fresh-csv.*/manifest.json`, frozen `cases/` files, control/mutation/candidate/holdout host reports, gated source/input snapshots, author and review request/response/application records, effective sampling, `candidate.patch`, review disposition and cleanup. Reconnect using the journal only; do not reset the marker or relaunch.

Local validation: 170 checks ran, 155 passed and 15 package-specific tests were skipped because pinned Aider is absent from the restored scratch environment. Its Fedora-qualified adapter/driver bytes are unchanged. Fourteen new tests execute trusted parser/reference/mutant fixtures through the Node protocol, check independent writer/reader expectations and disjoint generated inputs, preserve frozen output semantics, enforce typed reports and feedback filtering, test bounded workflow/holdout/review rejection, actual source-line limits, dataset immutability, review schema/transport and durable duplicate prevention. Docker/model integration tests use fixtures/mocks locally; actual Qwen/Fedora outcome remains pending.

## Actual Fedora result — failed

CODER-59 ran pin `5c7674ad4dc1f5bc9306e85dbe6ea40dec72ec6a` in `fresh-csv.ht8gk1x5`. Baseline and both sentinel mutations failed as intended; reference development and holdout controls passed. Qwen generated one applied parser response (585 completion / 2432 prompt tokens, finish reason stop). The candidate accepted an unquoted newline without advancing its index, repeatedly appended fields and exhausted the Node heap. The runtime exited, yielding an incomplete host report. No feedback repair, holdout candidate evaluation or review ran. The manifest reports passed false, models evaluated true and owned cleanup true. This is a candidate runtime failure, not seven completed behavioral-group failures.

Preserve this receipt, saved source and `coder-59-once`. [CODER-60](CSV_RUNTIME.md) separately qualifies synchronous call deadlines and explicit runtime-failure reporting, then replays these unchanged bytes with no inference. It does not retroactively change CODER-59, patch the candidate, resume the spent generation budget or connect the runtime to an active worker.
