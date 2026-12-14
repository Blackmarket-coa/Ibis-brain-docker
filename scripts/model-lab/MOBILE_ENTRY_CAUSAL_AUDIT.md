# CODER-105: exact continuation replay and guard/flag causal probes

CODER-104 failed after its two-submission assisted budget. Exact receipt:
`5b77e9a56396958094bf2410417fb6c630eee5672d4e78a5966ed85265f3adfc`
at `coder-tools/mobile-compiler-continuation.h6ng28oi/manifest.json`.
Six actual native requests/responses, two submissions/one repair, three snapshots/three
compiler runs/six modules, two behavioral executions and zero independent executions.
Both submitted bundles compiled. The first failed CLI/wiring (6/8 public groups passed);
the repair failed five groups (3/8 passed). Cleanup succeeded with no infrastructure,
phase or guard error. All 119 Fedora preflight tests had passed in 573.940 seconds.
Maximum prompt-plus-completion usage was 7,154 tokens; every reply finished with native
tool calls, within existing context/output limits.

## Source finding

The repair re-exported the functions but changed the CLI entry guard to compare the module
URL with a URL rebuilt from that same module URL. For the registered fixture file URLs,
this comparison is true even during imports. Its no-args branch can exit before helper,
wiring and rewrite observations execute. Several apparent helper failures can therefore
share an import-time cause. The helper also continues to filter unknown flags away rather
than reject them.

The pasted final diff was reconstructed as data only. Both reconstructed file SHA-256s
match the supplied receipt: entry
`91a8729931f27d7de1091dc71bf6c993cb6ae55e11f15d81400641c4ac26de4b`;
helper `6a6d31c6567b9788b5c8ddba040999f88094035dc7c50391c25f9f7309696763`.
No actual candidate code was executed locally where container isolation was unavailable.

## Offline server audit

`audit_mobile_entry.py --base BASE` binds the exact failed receipt and source/profile/
qualified compiler lineage. Verify both actual native submission bodies and applied
bundles, raw compiler/public reports, current tool histories, all usage receipts, rejected
terminal and both saved diffs. Preserve original sources, scores, receipts and spent budget.

Replay the unchanged reference and both exact model submissions. Construct three additional
disposable diagnostic derivatives of the final source using unique, exact text anchors:

- guard-only: restore the argv-versus-module-path entry guard; leave helper unchanged.
- flag-only: explicitly reject unknown flags; leave entry unchanged.
- both: combine those two changes.

These are disclosed human counterfactual probes, not generated repairs or replacement model
candidates. Missing/ambiguous anchors or source-budget violations block the audit. Never
write these changes into the saved trial or a live repository.

Expected public failure matrix:

| Source | Failed public groups |
| --- | --- |
| Trusted reference | None |
| Exact saved submission 1 | CLI validation, wiring |
| Exact saved submission 2 | Build bounds, CLI validation, rewrite preservation, version types, wiring |
| Guard-only derivative | CLI validation |
| Flag-only derivative | Same five as saved submission 2; import exit still masks pure helper checks |
| Both changes | None |

A passing derivative is diagnostic evidence only. Neither original candidate is accepted,
and the derivatives get no independent/private acceptance or model-authorship credit.

## Fixed observations

For exact saved-2, guard-only and both, run four fixed public observations through the
unchanged isolated module worker: import wiring, parseBuild(7), direct unknown-flag args,
and unknown-flag CLI. Record only bounded returned/status/value and synthetic project
read/write counts, bound to exact source/bundle hashes. Do not use candidate exception
names, messages or logs as classifier authority.

Verify import exit 2/null values in the final saved source, usable wiring/value 7 after the
guard change, unknown-flag CLI success with writes before the flag change, and rejection
before project I/O after both changes. The observation capsule has no arbitrary commands,
source paths, private cases or model-selected parameters. Module code still executes only
inside the existing container/in-memory-filesystem boundary.

Expected new work: six compiler runs/twelve modules, six public replays and three observation
processes/twelve fixed calls. Zero model requests and zero independent tests. Reference
failure, nonreproducing outcomes, stale/malformed observations, source revocation, cleanup
failure or changed lineage prevents a causal-diagnosis pass.

## Boundaries and validation

Same cached pinned Node/compiler/public workers, source gate, memory/CPU/network isolation
and original deadlines. No worker/oracle rewrite or relaxed timeout. No model engine,
weights/images download, paid API, live native-project write, production/owner service
change, worker enablement, historical acceptance or model promotion. Both pauses and all
earlier markers remain. Use the shared worker lock/new coder-105-once marker.

Local tests use trusted reference-derived stand-ins with these two defects and real Node
compilation/public observations; mocked model transport creates synthetic receipt fixtures.
They do not execute the reconstructed user candidate on the host or claim a server-source
replay. Actual Fedora audit remains pending.

Fetch historical Ibis object `14406d0ed9af7d6172e5ca335a77b02e3b3f905e` alongside the
exact qualification pin for unchanged legacy receipt binding. Run `bind_saved(BASE)` and
the scoped `test_mobile*.py` preflight before starting the offline service. A future model
experiment must remain separately bounded and retain both failed attempt scores.

Validation: all 133 scoped mobile tests passed in 81.883 seconds, including 14 new
causal-audit checks. Local execution used trusted synthetic stand-ins, never the reconstructed
user candidate. No actual server replay, model repair or independent acceptance is claimed.
