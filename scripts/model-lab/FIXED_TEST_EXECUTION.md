# CODER-78/79: snapshot-bound tests, then actual Next tool use

## Qualified prerequisite

CODER-77 passed all four known Python/TypeScript present/absent navigation/search cases.
Receipt `coder-tools/next-native-framed.m282gp5c/manifest.json`, SHA-256
`2bb9b021dde954bcd4f4bae22eef102ef61771994bb53443a7e104916b436488`:
passed/native_navigation_passed/models_evaluated/owned_containers_cleaned=true, 11 model
requests and 11 responses with usage, no error/cleanup/guard error. Three finals were fenced;
Python absence was plain JSON. Raw-JSON-only compliance remains false and is not hidden by
normalized acceptance. Per-case native call counts were 3, 2, 3 and 3. This qualifies the
explicit framing profile for those known read-only cases, not coding or arbitrary execution.

## Fixed tool authority

fixed_test_tool.py exposes only run_acceptance(snapshot_id). The ID identifies a server-
registered, approved and secret-scanned source snapshot plus the fixed profile/oracle digest.
There is no command, file path, working directory, test filter, runtime option, profile choice,
source upload or supplied success field in the model arguments. Unknown IDs, extra fields,
path strings and duplicate JSON arguments are rejected before execution.

The one allowed profile is fresh-cache-contract-v1, reusing CODER-74's unchanged host oracle,
Node adapter and eight development groups. Tests/reference implementations and private runtime
logs remain outside model context. The candidate runtime receives only read-only registered
source and the trusted adapter. A returned behavioral result must be a complete consistent
host report; return only public failed-group names and bounded public violations. A runtime
failure is distinct from behavioral failure and never becomes an all-green or incomplete
behavioral report. It returns a fixed failure code, not raw exception/log text.

Check current source authority, snapshot bytes, scanned copy and frozen profile before and
after execution and before cached-result reuse. Withdrawal/source/cache/profile change blocks
release and discards the current copy/receipt. One execution per registered snapshot per
qualification process; valid repeated calls return defensively copied current receipts.
Malformed reports or backend exceptions consume that snapshot's budget rather than triggering
another run. Re-registering the same ID cannot reset it. Durable stage markers/worker lock
bound the qualification job; long-running worker restart recovery is not qualified here.

No arbitrary shell or test code is granted. New repository/language profiles require separate
qualification. Model-written success statements cannot replace host evidence or independent
release review.

## Combined offline controls and native cases

qualify_test_execution.py first binds the exact CODER-77 receipt, lineage and all four saved
case artifacts/evidence. Run the following controls through the new registered tool before
model loading: trusted reference pass; buggy baseline and four deliberate mutations fail
(including their intended groups); startup-error fixture classified as runtime failure;
repeat calls reuse receipts; withdrawn snapshot blocks execution and discards its copy;
forged success, shell/path/filter/unknown-ID arguments are denied. The kernel transaction is
unchanged except that it reuses the registered gate instead of rescanning into a second gate.

On --with-model, proceed only after those controls pass. Register three fresh snapshots,
then ask Next to natively test and report a passing case, a behavioral failure and a runtime
failure. The model sees only its assigned opaque ID, the tool schema and actual public tool
results, not source/reference/test implementations or labels identifying which outcome to
expect. Its final JSON must match the actual result for that exact snapshot: snapshot_id,
passed, runtime_failure and sorted failed_groups. At least one fresh execution triggered by
a real native call is required per case; correct prose or cached-only evidence cannot pass.
A second call may reuse the current receipt but may not rerun tests.

At most three model turns and two native calls per case, three cases, nine model requests
and 768 tokens/request. No coding author/repair, model review, seed sweep, fallback or retry.
Keep the qualified Next weights/engine, publisher sampler/seed, 8192 context, original 16
physical CPU allocation and explicit raw-JSON-or-single-fence decoder. Load one model once,
after controls. Preserve all old spent markers; the combined run creates coder-79-once.
The offline component logic runs inline, without a separate coder-78-once service/receipt step.
Default invocation without --with-model is offline-only and cannot qualify Next tool use.

A normal combined pass entails seven offline executions plus three model-triggered executions;
repeat receipt lookups do not increase execution count. Record actual counts, native history,
whether each call performed execution, raw responses, profile/source hashes and full private
host reports separately from public model replies. Both preflight and final guards, and owned
cleanup, must succeed. Component qualification alone and native-test-tool qualification are
separate fields. Root success with --with-model requires both; model_qualified stays false.

## Isolation and limits

Reuse the existing inspected Docker restrictions: Node image pinned and --pull=never,
network none for tests, read-only candidate/runner mounts, non-root/no extra capabilities,
512 MiB/2 CPU per test runtime, bounded heap and existing invocation/operation/host deadlines.
The oracle stays on the host. VM is not a security boundary. The private model HTTP client
shares only its engine namespace; no host ports or production sources are exposed.

Keep the existing worker lock, both pauses, 40 GiB reserve plus 6 GiB headroom, 128 GiB
available RAM before the 96 GiB engine, 45-minute internal and 50-minute outer budgets.
No download, package installation, new framework, guide adoption, weight change, worker
connection or production/assistant change. The registered sources are synthetic fixtures;
this does not authorize arbitrary commands or unregistered repository tests.

## Validation and execution

All 148 local lab tests passed (19 new). Tests use actual SourceGate permission/copy checks,
actual Node reference/mutation/startup controls and the real tool manager. Controlled model
responses exercise native invocation and truthful pass/failure/runtime reporting. Unknown
arguments, source/cache/profile changes, withdrawal before/during execution, malformed reports,
spent budgets, prior receipt binding and cleanup/final guard failures are covered. Model/scanner
fixtures in tests are not actual Fedora qualification; the server uses existing real Gitleaks,
Docker and Next components. No hosted CI is requested or claimed.

```bash
python3 -B -m unittest discover -s scripts/model-lab -p 'test_*.py' -q
python3 -B -u scripts/model-lab/qualify_test_execution.py --base "$HOME/llm-benchmark.r4fQz399" --with-model
```

Fedora outcomes remain pending. A pass qualifies this fixed tool/profile and three native
reporting cases; it does not prove code repair ability, grant editing or enable broad coding.
Keep CK-15/16/19 and both pauses open. Next integration must separately bind any edited
candidate as a new approved snapshot and retain independent acceptance/review.
