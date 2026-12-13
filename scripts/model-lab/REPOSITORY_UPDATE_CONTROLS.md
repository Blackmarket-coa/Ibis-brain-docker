# CODER-97: real Ibis repository update-script controls, fake Docker only

CODER-96 completed the fresh planner task on its first submission: exact receipt
`328b667a8fb3e9aec4582e488ccbdf837ea72313f75a1aeea3cc4c599811145b`, four requests,
one accepted submission/no repair, public/private pass, host-finalized status awaiting_review
and clean teardown. Exact code review/replay passed. PR 43 is merged. Preserve this result and
all previous failures/markers; it is not broad or unattended qualification.

## A practical pinned repository task

Repository: Blackmarket-coa/Ibis-brain-docker. Checked commit:
`14406d0ed9af7d6172e5ca335a77b02e3b3f905e`.
Target: `scripts/update_all.sh`, Git blob `72050a6a9184d9aff9d05cedda0d3acf4a5f277e`,
SHA-256 `0108ef28dc491939f94afb14ad3a32f7c9565ba9cceb61dbbd7fe15f4a55164e`.
The exact 68-byte committed file uses CRLF and runs build followed by up without checking
build success or selecting a repository directory. This can start existing images after a failed
build, and uses the caller's Compose project. This finding comes from actual repository code,
not an injected defect. There is no open issue required to reproduce it.

The fixed owner contract requires a Bash/LF script, no arguments (exit 64 before Docker),
script-location repository-root selection including spaces/metacharacters, exactly one
`docker compose build --parallel`, then exactly one `docker compose up -d` only if build succeeds.
Preserve the exact failing command's exit status and zero on success. Do not add pulls/retries,
extra Docker operations, runtime project-file writes or edits outside this file. The complete
contract is frozen in repo_update_task.py. No repair is applied or model run in CODER-97.

The qualification checkout must contain the historical commit object as well as the new
qualification commit. The operator command fetches both explicitly. Compare the working target
bytes against the Git show/rev-parse result for the exact historical commit/path and against
both pinned SHA-256 and Git-blob hashes. The current default branch may move; this is a pinned
historical task, not a claim to have tested a later branch. Future patch review must check
current base before integration. Never use a different branch/file silently.

## Tests execute only fake Docker in an isolated fixture

The pinned existing Node image runs a trusted adapter and /bin/bash. Only the approved script
snapshot and trusted adapter are mounted read-only. No real repository Compose configuration,
credentials, owner state, Docker daemon socket or other host service is exposed. Node creates
an inert temporary project and a fake Docker executable first in a controlled PATH; the shell
receives a minimal environment with no inherited Docker settings or secrets. It is invoked
explicitly with Bash, avoiding mode/shebang ambiguity. Git mode stays unchanged.

The fake command records arguments/cwd and returns host-selected build/up statuses; it cannot
manage containers. Inspect the result, exact command order, cwd, exit status, project contents/
file modes and stub integrity. Timed shell calls use 1500 ms, bounded output/traces and fixed
protocol classifications; no untrusted stdout/error text becomes a test verdict. The pinned
runtime is network-none/non-root/read-only, one CPU/256 MiB with a 128 MiB Node heap, bounded
PIDs and private tmpfs, using existing source/scanner/authority/deadline controls. Startup checks
require Bash and reject a visible daemon socket. Docker isolation, not fake-command naming,
provides the host boundary. These finite tests are not proof against arbitrary test evasion.

Require reference success and original/five mutation failures in six public and three separate
independent groups. An explicit LF-only diagnostic of the original must also fail the build-
failure group, proving that line-ending repair alone leaves the fail-closed defect. Never
normalize the original source silently: the raw original, diagnostic and model outcomes are
distinct. Mutations cover continuing after a failed build, caller-cwd use, masked up failure,
unquoted root paths and accepted unexpected arguments. Eight sources × public/private = sixteen
fresh runtime executions. The private suite covers broader failure-status/path/argument matrices.
A broken protocol or incomplete/timed-out execution cannot count as an intended negative control.
Different correct implementations with explicit exit checks are accepted; set -e is not mandated.

Reuse the exact existing pinned Node image with --pull=never, read-only approved nested source,
shared worker lock and new coder-97-once. Owned runtime cleanup and final raw Git/source/profile/
authority/resource guards must pass. Bind the exact prior CODER-96 root, recomputed profile/
lineage, reviewed source and public/private host results. Source scopes allow only the exact
nested target; existing cache/planner profiles and qualified files remain unchanged.

## Scope and outcome

passed/component_qualified mean offline task/runtime controls qualified, not that a model fixed
this real script. No --with-model mode, model-weight read, inference/author/repair/reviewer,
engine load, download/install/build, paid API/CI request, actual Docker Compose operation,
repository repair, owner/production service change, ledger write or worker enablement. Both
pauses and all old markers remain. Only disposable fake projects execute trusted control scripts.

After the component passes on Fedora, bind its receipt and prepare the bounded native model
trial against this same pinned original. Save any successful model patch for review; do not
run the patched update script on the server or merge/deploy it as part of qualification.
No such next model trial is implemented or launched by this step. Broad/repeated/reviewer/
unattended readiness stays open. Local real Node/Bash/SourceGate controls use controlled Docker/
scanner/host observations; the actual Fedora result is pending. README records local test counts.
