# CODER-92: exact saved candidate audit without another model call

## Distinguish code and final reporting

CODER-91 receipt: coder-tools/native-evidence-episode.j0kq97uf/manifest.json, SHA-256
`0b2b945c6a569ea4cd08f0f7944920aaafd8a3584d5089e2e1a9dee378fefc06`.
Integration controls passed. Five real model requests/responses, one accepted submission,
zero repair, two actual model snapshots/parses and one behavior run. The actual candidate
passed all eight development groups. Root development_passed stayed false because that field
is set only after an accepted final summary; inspect per-submission execution evidence.

The final response contained text tool markup, no native tool_calls, finish_reason=stop and
85 output tokens. The strict JSON decoder correctly rejected it. The text named another
snapshot and was never executed. This was not token exhaustion or a new failing code version.
No independent candidate acceptance ran in CODER-91. Preserve its failed status, every raw
response, original receipt, source versions and coder-91-once. PR 39 is merged.

Exact candidate digest:
`5106840c564a001fba4be0d82bfb65923ecf1082802b5b9b09046e430f852252`.
The applied edit renames the earlier refresh lookup to existingPendingMap, removing the
lexical collision with the later pendingsMap declaration. Do not infer general coding quality
from this assisted known-task fix or accept model prose as execution evidence.

## Offline verification

Bind the exact failed root receipt, current source fingerprint and recomputed qualified
execution profile `fe8ed15a1ff852c72acd3bb032de1ff351bb0a48f3432859d7f09a0fdc13b6d8`.
Hash-check the original native submission, actual applied raw file, parent/child IDs, recorded
per-submission public pass, fresh native tool execution, full host-verification report and
exact diff. Reproduce the final JSON rejection without treating markup as a call or replacing
any model response. No response repair, new inference or retroactive acceptance is permitted.

Scan the exact saved source into a fresh approved read-only audit snapshot. Reuse the unchanged
qualified rich-evidence parser/test tool and independent final verifier. First run reference
and NUL-identity mutation controls through public and private checks; require intended outcomes
including the mutation's identity groups. Then reproduce the saved candidate's eight-group
public pass and run the three separate private groups previously unreached. No source changes
or model feedback/retries occur. Record full evidence under a new audit profile workspace.

The host_execution_summary is explicitly host-derived from the fresh audit, not model-reported
and not retroactive CODER-91 success. New snapshot ID binds this new audit policy/source; source
bytes/hash stay unchanged. Candidate results are finite known-task evidence awaiting review.

## Status semantics

- passed/audit_completed describe successful diagnostic verification and valid controls,
  cleanup and final lineage/authority checks.
- candidate_checks_passed requires the fresh public pass and independent pass. A well-formed
  independent failure can leave the audit completed/passed while candidate_checks_passed=false
  and status=candidate_checks_failed; no promotion follows.
- Missing/inconsistent reports, failure to reproduce public success, failed controls, cleanup
  or final guards invalidate audit success.
- candidate_qualified/model_qualified/automatic_coding_enabled/worker_connected remain false.
  The historical task episode remains failed regardless of this separate candidate result.

No --with-model option, model/engine reads, generated repair, new package/download/build,
paid API/CI request, production/owner-service change or worker enablement. Use worker lock and
new coder-92-once; retain all old markers and both pauses. Same pinned Node image, inspected
non-root network-none read-only source/runner mounts and existing parser/behavior resource,
heap, source/copy/permission and deadline controls. Final receipt/code/authority checks follow
owned cleanup. A 10-minute outer service is sufficient for this bounded audit.

## Local evidence and next design decision

Local code reconstructed from the supplied diff matched the exact saved digest, passed 8/8
public groups and 3/3 independent groups in actual Node. The Fedora Docker audit is still
pending. Unit tests use actual Node oracles with controlled scanner/container/host observations
and synthetic binding fixtures; no actual model call occurs. README records final counts.

After the audit, evaluate host-generated terminal execution receipts rather than requiring
another model call to echo machine-known facts. That is a separate completion-policy change:
require mandatory edits/tests and current source/authority, run independent acceptance and
render host truth; optional prose cannot change execution status or authorize more edits.
Do not weaken the existing final decoder or rewrite CODER-91. Broader repository, repeated/
fresh tasks, independent reviewer and unattended worker gates remain open.
