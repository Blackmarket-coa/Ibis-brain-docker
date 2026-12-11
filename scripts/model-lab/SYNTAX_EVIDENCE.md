# CODER-89: exact parser identifier and bounded approved-source context, offline

## CODER-88 remains failed

Receipt: coder-tools/snapshot-native-episode.836o6h8t/manifest.json, SHA-256
`b29c269762ba759abb9bccb0599a8c93ed6951e3e2413cad91f2ab0d7d9d7c77`.
Seven actual model requests/responses, two accepted versions/one repair, three parser runs,
zero behavioral executions. Both submitted versions failed duplicate_binding (line 64 then
65). The final response hit its 768-token cap, contained multiple objects/prose and text tool
markup, and was correctly rejected. Text markup is not a third native call or applied edit.
Cleanup passed. The current-ID/required native phases progressed through two submissions and
tests in this run; final reporting and code correctness did not pass. Preserve all scores,
original bytes and coder-88-once. PR 37 is merged.

The final applied diff leaves const pendingsMap earlier and let pendingsMap at line 65. Changing
promise structure did not remove that duplicate. The final model prose instead mentioned
innerPromise; do not use model explanations as trusted parser findings. No behavioral result
or independent final acceptance exists, and increasing final tokens does not establish a fix.

## New feedback component, not a repair

syntax-evidence.mjs parses approved source only using SourceTextModule and bounded Node --check.
Never link/evaluate candidate code. Extract at most an 80-character ASCII identifier from the
trusted parser's anchored duplicate-declaration message. Release only that identifier, fixed
category and bounded source line; never release the raw message, stack or stderr. Unsupported
names fall back to null rather than being reconstructed or inferred.

syntax_evidence.evidence_reply validates the complete bounded schema, duplicate fields,
category/identifier consistency, source presence and source line bounds. Reuse the earlier
core diagnostic validator and add exact source hash/filename. Build nearby context on the host
from the approved bytes: at most two lines before and after the error (five total). Text must
match whole source lines exactly. Oversized lines are explicitly omitted, never silently
truncated or replaced. Per-line byte/JSON limits and a 4096-byte total reply cap apply.

Context is labeled untrusted-approved-source-lines; it is data, not instructions or authority.
The parser identifies a name; this helper does not infer declaration scopes, manufacture a
previous-declaration location, prescribe a repair or claim a parse is a behavioral pass. No
AST package, lint framework or new dependency is installed. Any later model integration must
retain source/secret/authority checks and treat source comments as untrusted data.

## Exact saved-candidate replay

qualify_syntax_evidence.py binds CODER-88's exact failed receipt, previous source fingerprint/
lineage, both native submissions, actual applied raw files, parent/child chain, source hashes
and saved syntax verdicts. It also binds the truncated non-native final and verifies that
those textual edits did not become the final source. Expected source hashes:

- Initial: fbc684271eebc4d17fa77b068cd8d58d0a53511ec45f85ea2dd3c43c44015a94
- First submission: f3ea61c7fcde277ed8594484ff20b3a1bbabaee4add493c12f99257fc4d79a89
- Second submission: 810ba4c45e489aa12b1a0625c0fd08797bcfb3a9bec3ca36325f0f4100d4ad40

Secret/version-scan exact saved bytes into fresh approved synthetic snapshots. Six parse-only
controls: initial, both submitted sources, trusted reference, another syntax error and
throw/loop source that must not execute. Initial/final names are independently expected as
pendingsMap; the first candidate's identifier is taken from the real parser and source-bound,
not guessed from the model prose. Record actual per-case identifier/line/hash/context.

Same existing pinned Node image and inspected non-root network-none read-only source/worker
mounts, pull=never, 256 MiB/one CPU/128 MiB heap and bounded parser/host deadlines. Check source/
authority/copy before and after parsing and final receipt/code/authority after owned cleanup.
Retain raw stderr as private evidence only. Cleanup or guard failure invalidates success.

New coder-89-once with the existing worker lock. No --with-model option: zero model calls or
weight reads, no candidate repair, no behavioral run, no live tool-profile replacement, new
download/install, paid service, production/owner-service change or worker enablement. Preserve
all earlier markers; both pauses and broader coding/reviewer qualification remain open. A
pass qualifies this offline evidence component only. Later integration and actual model
benefit need separate evidence; this does not promise the model will use richer feedback well.

Local tests use actual Node parsing plus controlled scanner/container/host fixtures. Original
and final code reconstructed from supplied evidence matched their exact hashes and reproduced
pendingsMap at lines 64/65 locally. The first complete saved source is verified on Fedora,
not invented for local tests. Actual Fedora qualification remains pending; README has counts.
