# Trusted draft publisher (opt-in, staging first)

The model never receives a GitHub credential. The publisher is a separate
trusted-host adapter, not an API mutation route, model tool, or active scheduler
feature. The only initial destination is Blackmarket-coa/free-black-market,
base main. It accepts existing regular source files under the four approved
application src directories; no workflow, configuration, new-file, delete,
rename, executable-mode or symlink operations.

After independent review and integration, a trusted operator/planner supplies
a separate immutable approval object to `publish_draft`:
request, repository, base_branch, base_commit (40 lowercase hex), ci_reviewed
(true only after checking the exact pinned base's workflow triggers and safe
CI settings), and files (path -> base_sha256 and artifact_sha256). This is not
an owner API request body or model output. `OwnerReviewSource` checks the real
approved owner plan and review bytes. The task base must be the SHA-256 of the
exact original file bytes; other base representations are rejected. The
trusted host passes a separately provisioned least-privilege repository token
to `GitHubDraftAPI`; do not put it in prompts, logs, worker environments,
arguments or a shared directory.

The publisher compares the current base, full recursive tree, exact base and
artifact bytes, exact approved paths, new tree, and parent/commit identity.
It creates a deterministic request-specific branch and draft PR only; on
uncertain writes rerun the same approved intent to reconcile via reads.
No force-push, branch update, merge, issue closure or deployment operation is
implemented. Existing ready/closed/mismatched PRs stop rather than reopen.
A moved main stops the run; no automatic rebase or approval substitution.
Created but unreachable Git objects may remain after failed attempts.

Before enabling: qualify live GitHub credential permissions, protected main,
safe branch and PR CI, and any external webhook/deployment integrations.
Keep the approval in operator-private storage. Run this adapter from a
trusted coordinator only, never grant its credentials to the inference
service. Local state rechecks cannot atomically synchronize an owner
cancellation or external branch change with a remote GitHub write; serialize
owner publication decisions and reconcile any uncertain result before
further actions. The adapter has no remote rollback authority. Unit tests use
a fake GitHub service and actual local owner/review fixtures; live GitHub
publication using this adapter and production service integration remain
separate acceptance gates. No automatic invocation is added.
