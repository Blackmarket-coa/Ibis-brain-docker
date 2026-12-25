# Continuous approved development queue

BB verified two real FBM source repairs unattended, using two socket-local agents.
This replacement dispatcher removes the one-recipe timer limitation. It does
**not** give the model general execution, GitHub-write, merge or deployment rights.

- Existing discovery still runs every 30 minutes and adds initially paused findings.
- A single five-minute queue service selects approved, discovered FBM issue packs
  in catalog order. It recovers an admitted queued request first, never repeats
  completed work, and stops at authenticated owner review.
- One or two independent source tasks per pack; up to one retry per task.
  Exact immutable source, choices, reviewed reference and independent test
  harness must be prepared before approval. Each new issue must have reproduced
  failures and a green reference in the existing isolated dependency image.
- The root-owned approval catalog pins the issue, exact base commit, pack and
  harness bytes, task IDs and the sealed wave runtime. The root broker accepts
  only probe/launch/stop for that bound work; no arbitrary command or unit.
- The empty initial catalog intentionally runs no inference. Existing BA and BB
  artifacts remain in owner review. Discovery remains active, but unqualified
  CI, plan, log and issue signals do not become executable.
- Pause new development with `touch ~/llm-benchmark.r4fQz399/development-qualified-queue/PAUSED`.
  Already-running bounded work can finish. A paused admitted plan, ambiguous
  launch or failed admitted request requires operator reconciliation before
  another launch. Never clear an active marker or failure to force a rerun.
- No full repo suite, browser/database integration or production deployment claim
  follows from an isolated pack result.

## Install once after reviewing and merging

On the existing Fedora operator account, run `install_development_queue.sh`
from the verified `development-continuous-bc/scripts/coder-tools` checkout.
It preserves existing catalog approvals, activates the new timer, and disables
only the completed BB timer after successful startup. No production restart.

## Admit another qualified pack

An independently reviewed preparer places private, byte-exact `pack.json` and
`test.mjs` in
`~/llm-benchmark.r4fQz399/development-qualified-queue/packs/<discovery-request>/`
(directory mode 0700; files mode 0600). The schema is the existing PreparedWork
finite-choice schema. Review the source, required preserved behavior, red and
green test receipts, and all choices before approval. Use
`python3 -B propose_qualified_pack.py ISSUE` to generate the candidate catalog
without writing any privileged state. The owner can atomically replace
`/etc/ibis-development-queue/catalog.json` with the reviewed JSON (root:root,
0644) only while the dispatcher is idle. Never approve model-generated test
code or arbitrary executable paths through the catalog. The next timer will
pick up the entry once discovery has registered it. No new broker installation
per pack.

## Inspection

```bash
systemctl list-timers ibis-development-queue.timer ibis-development-discovery.timer --no-pager
sudo journalctl -u ibis-development-queue.service -n 60 --no-pager -o cat
```

The catalog is an explicit qualification gate, not an autonomous planner.
Automatic independent task decomposition/test preparation and draft publication
are separate capabilities still to be completed.
