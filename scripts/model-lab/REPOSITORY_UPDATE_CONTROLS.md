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

## Fedora host-preflight launcher correction

The original Fedora preflight ran 354 tests and stopped with five shell-fixture startup errors
before any CODER-97 service launch was shown. The test helper started update-worker.mjs directly
on the host, while that worker intentionally rejects a visible Docker daemon socket before its
ready frame. A controlled Node reproduction of socket visibility returns exit 2 and no ready
frame. This explains the observed shape; host socket visibility itself was not included in the
supplied log and remains an inference until the new runtime-selection check runs on Fedora.

Preserve the failed checkout/lab-tests.log. Do not disable the socket guard, hide/remove the
host socket, skip tests, reset attempt markers or reinterpret fixture failures as model results.
The qualification worker/task/reference/private oracles/pins are unchanged. The correction is
only the unit-test launch path and its tests. When Docker is available, Bash fixture tests use
the existing pinned Node image with --pull=never, no network/socket, read-only narrow source and
copied trusted-runner mounts, UID 65534, dropped capabilities/no-new-privileges, one CPU/256 MiB,
no swap, 64 PIDs and private tmpfs. Permissions change only on disposable fixture copies.
A random exact container name plus owner label restrict cleanup; startup diagnostics retain
bounded stderr. An unavailable or failed isolated runtime never falls back onto the host.

A host fixture fallback is allowed only for trusted local unit controls when neither Docker
nor a visible daemon socket exists, matching the development environment. This is not an
execution option in actual qualification or for model candidates. Six regression tests cover
selection, refusal without isolation, resource/mount flags, exact owned cleanup and the
unchanged worker's visible-socket rejection. All tests remain required. Local actual Docker
execution is unavailable; Fedora container execution and CODER-97 qualification remain pending.
The operator block checks coder-97-once is absent before starting; it never removes a marker.

## Confirmed Bash capability correction

The second Fedora preflight ran 360 tests and stopped with five Docker fixture startup errors
(exit 2, empty bounded stderr); it did not launch CODER-97. A separate isolated probe confirmed
that the historical Node 24 Alpine image has no /bin/bash or /usr/bin/bash and no visible Docker
sockets. Missing Bash explains the isolated startup failure. The earlier host-socket explanation
was a hypothesis, not a verified Fedora finding; retain both failed logs without changing them.

The cached image sha256:873f586f3794f52281bd039bf02c048a0be08fde619338f9941bad1eb6b34530
was probed on Fedora: Node v24.22.3, x64, /bin/bash available, Bash 5.2.15(1)-release exits 0,
and neither Docker socket visible. repo_update_runtime.py pins this task-specific image by
content ID and rejects a different ID, non-linux OS or non-amd64 architecture before creating
the attempt marker. Fixtures and actual shell controls override the entrypoint to Node.
The new runtime module is included in the qualification source/profile fingerprint and the
receipt records shell_runtime_image. Historical Node/model/planner profiles remain unchanged;
update-worker.mjs, socket guard, original script bytes, task contract and oracles are unchanged.
No image pull/build or model call is added. Run all required tests on Fedora before launching
CODER-97, only if coder-97-once is absent. Never delete/reset it. Both pauses stay set.

Validation: the full 361-test local model-lab suite passed; after the final receipt-field and
pre-marker regression additions, all 27 targeted repository-runtime tests passed. Trusted local
Node/Bash fixtures executed the shell controls. Docker
command flags and identity rejection are checked with controlled observations; actual Docker
execution is unavailable locally. The owner's isolated Fedora capability probe passed, but the
full corrected Fedora preflight and offline component qualification remain pending.

## Fixture stdin correction after the Bash-capable image probe

The Fedora retry at 55ecaf4 verified the exact cached Linux/amd64 image, then ran 362 tests
and stopped with five errors during protocol calls. The fixture worker now reached readiness
but exited 0 with empty stderr before completing requests. No CODER-97 journal entries were
present. The fixture docker run command omitted -i, closing stdin before the interactive
host request/response sequence. Add -i and require it in the command regression check.
The actual qualifier already specifies -i; its source/profile, runtime pin, worker, task and
oracles are unchanged by this correction. Preserve the failed logs, all markers and both pauses.
Local validation: all 27 targeted repository/runtime tests passed. Actual Docker stdin lifetime
and the full corrected preflight remain to be checked on Fedora; no model or Compose ran.

## Confirmed noexec scratch mount and task-specific executable fixture area

The corrected Fedora preflight at 9e3db24 completed the protocol but rejected the trusted
reference: argument handling and source format passed; every group invoking mock Docker failed
the command-trace assertion. No CODER-97 service launch was shown. A separate isolated probe
returned mock_error=EACCES, null status and /tmp options rw,nosuid,nodev,noexec,relatime.
Thus the trusted mock executable could not run from the existing /tmp mount.

Add a separate /shell-fixtures tmpfs, bounded to 64 MiB with rw,exec,nosuid,nodev,mode=1777,
only for this task's fixture and qualifier containers. Leave their /tmp configuration and all
historical runtime/Session profiles unchanged. Pass that fixed scratch root explicitly to the
shell worker; reject unapproved roots. Trusted local no-Docker fixtures retain /tmp. The actual
qualifier inspects the exact declared scratch mount before starting the worker, records it in
the receipt and fingerprints the changed task runtime/worker/qualifier sources. Keep image,
stdin, non-root identity, no network/socket, read-only source/runner mounts, capability drop,
no-new-privileges, resource limits, original 68-byte script, task contract and all oracles.

Validation: all 29 targeted local repository/runtime tests passed, including exact scratch
inspection refusal and unapproved-root rejection. The full 364-test model-lab suite also passed.
Local shell execution uses trusted Node/Bash; actual Docker is unavailable locally. The owner's
noexec probe is real Fedora evidence; the corrected executable scratch profile and full Fedora
preflight/component qualification remain pending. No downloads, inference, real Compose or
production changes; both pauses and all historical attempt markers remain intact.
