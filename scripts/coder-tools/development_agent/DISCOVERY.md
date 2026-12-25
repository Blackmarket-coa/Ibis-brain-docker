# Continuous development discovery (opt-in)

Discovery is the intake stage, not an executor. It discovers work even if the
owner queue is empty. A configured repository is inspected via bounded,
read-only GitHub requests for open non-PR issues, latest completed failed workflows on the exact current main commit, and Markdown planning checkboxes in conventional plan/roadmap/
backlog/TODO/checklist files. Explicitly allowlisted Docker containers and
systemd services are read through bounded recent logs; only error categories
and counts are retained. No raw log text, issue bodies, issue titles, or plan
item text is included in task instructions.

The selected parent and repository scope must be reviewed by the operator.
Do not repurpose an unrelated or narrow historical parent as a general
repository approval. Discovery does not create parents or rewrite the approval
policy. The parent must exist in the actual owner ledger and policy and be
pinned by the SHA-256 of canonical JSON containing its id, request, source and
digest. The parent pin is rechecked within the existing follow-up transaction
when the task is created. Newly identified issues are represented by ordinary
owner follow-ups starting **paused**; this grants no execution authority.
Duplicates use stable identifiers (repo/issue number, workflow/head, document
path/item hash, or approved service/error category), including across retries
and controller restarts. Existing cancelled or completed tasks are not reopened.

## Configuration

Create a private operator-owned directory
`~/llm-benchmark.r4fQz399/development-discovery` (0700) with a reviewed
`config.json` (0600):

```json
{
  "max_new": 8,
  "sources": [
    {
      "repository": "Blackmarket-coa/free-black-market",
      "parent_request": "approved-discovery-parent",
      "parent_scope_sha256": "<64 lowercase hex digits from the approved parent>",
      "containers": [],
      "units": []
    }
  ]
}
```

Only explicitly approved organization repositories and local service names
may be added. Private GitHub repositories are reported unavailable; this
initial transport requires no token. For plans, this scans up to 12 eligible
Markdown files and 30 unchecked items per file, not arbitrary prose,
ChatGPT Library content or other private documents. GitHub scans are bounded
to the newest 50 open issue rows and one complete page of at most 100
workflow runs on the current main SHA. A newer successful or in-progress
run of the same workflow supersedes an earlier failure. Moving main refs,
truncated workflow/tree pages and invalid sources are reported unavailable,
not as zero defects. Explicitly named Blackmask plan paths remain owner-only
and are excluded from automatic intake. Log scans use overlapping 45-minute/
200-line windows (for a 30-minute timer) and 256 KiB per service; high-volume
logs or missed scans can still leave gaps. Error
categories are triage signals, not reproduced defects. Use independently
verified scoped tests to admit actual development work.

Run from the pinned IBIS repository on the server:

```bash
python3 -B scripts/coder-tools/run_discovery.py
```

This previews findings without changing the owner ledger. For intake, the
operator must separately approve the source scope/configuration and create
`INTAKE_ENABLED` in that private directory, then use `--intake`. Both the
opt-in flag and config are checked before each mutation; a `PAUSED` file
stops the scan/intake. Existing worker pauses are independent and must stay
in place. One process holds an exclusive discovery lock; no model is loaded,
no engine service or production container is restarted, and no GitHub writes
are made. An operator-installed timer can invoke this same bounded command;
this repository change does not install or enable a service/timer.

The scan also emits bounded read-only triage of up to 500 paused discovery
children. A CI task whose exact identity binds a historical main SHA is
reported as historical, not reopened, closed, or considered a verified defect.
Missing evidence is inconclusive. All triage remains non-executable.

A separate planner must verify current source, reproduce actual defects,
freeze task-scoped acceptance tests and independently approve a pack before
the development scheduler can execute anything. This initial discovery
does not yet autonomously produce safe general coding patches, change owner
policy, register development plans, or publish GitHub PRs.
