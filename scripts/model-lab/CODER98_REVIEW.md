# CODER-98: repaired repository-script candidate review

Decision: contract-review-pass for the exact candidate below. This is a separate assistant
static review plus replay of existing fixed oracles, not a qualified autonomous reviewer,
new held-out evaluation, deployment approval or modification of the server trial receipt.

## Exact evidence

- Trial checkout: bdf673065efd9244ed45eb4f55d2a69b5ddbde08.
- Owner-supplied receipt: coder-tools/repo-update-native.8vmit2n3/manifest.json,
  SHA-256 25971d32bc7a7ad40cae218cae2fcb95aa8afc62fc367af1649d9b59f99c4289.
- Owner output: passed/episode_completed/development_passed/independent_acceptance_passed true;
  first_submission_development_passed false; six requests/six responses with usage;
  two submissions/one repair; owned cleanup true; no error, cleanup error or guard error;
  status awaiting_review.
- First submission failed build_failure and caller_directory on exact exit-status checks.
  The second submission passed all public checks and the final private check on Fedora.
- Candidate: reviewed-candidates/coder98-update_all.sh, exactly 540 bytes with SHA-256
  bb6d408a2b2b9c79a4b4bbe33c928ee21f6199b6778fc572711fb922f3c37a3e.
  The supplied final source was reconstructed and its hash matched before review/execution.
  Its text has not been refactored or normalized beyond those exact verified bytes.
- Repository main checked at 3f70199f21be11a4bdcb681c2a85bc873b629115. Its real
  scripts/update_all.sh still has original Git blob 72050a6a9184d9aff9d05cedda0d3acf4a5f277e.
  This review archive leaves that target and all qualified code/profile files unchanged.

## Contract review

| Requirement | Observed implementation |
| --- | --- |
| Bash and LF | Exact source starts with #!/bin/bash and has Unix line endings. |
| Reject every supplied argument | Argument-count branch exits 64 before any Docker call. |
| Own repository root; quoted paths | BASH_SOURCE, dirname, cd and resulting path expansions are quoted; current fixed path cases pass. |
| Exact build then up | Only docker compose build --parallel and docker compose up -d appear, in that order. |
| Preserve failed build status; skip up | Disable errexit for build, capture BUILD_EXIT immediately, restore errexit, then return the captured nonzero value. |
| Preserve up status | Successful up reaches exit $?; failed up exits with that command's status under set -e. |
| No runtime project writes | The script only computes variables, changes directory and invokes the two declared commands. |

No correctness defect was found within the declared fixed-runtime task contract. The final
set -e/exit sequence is valid; changing it would create a different candidate and hash.
This review makes no live Compose, inherited-environment or wider deployment compatibility claim.

## Replay and scope

reviewed-candidates/coder98-review-replay.json records actual local execution of this exact
source through the existing fake-Docker fixture: all six public groups/73 assertions and all
three existing private groups/192 assertions passed with runtime exit 0. These reuse the
existing suites; they are not fresh unseen tests. The recorded local runtime is trusted
host Node/Bash (Docker unavailable locally), distinct from the owner's actual Fedora trial.
No new model calls, real Docker Compose commands, source application or production changes.

The .sh file is an inert review archive (Git mode 100644), not the real update entrypoint.
The server's historical receipt remains awaiting_review and is not rewritten as accepted or
promoted. Preserve both coding pauses and all attempt markers. Any later application requires
a separate current-base change and review; preserve replay of the original qualification
snapshot, whose source guard still expects the original script bytes. Broader multi-file,
reviewer and unattended reliability qualification remains open. This is one repaired success,
not a first-submission success or evidence of general coding readiness.
