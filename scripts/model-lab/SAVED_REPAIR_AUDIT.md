# CODER-73: audit saved repair failures without inference

## CODER-72 actual Fedora result

Receipt `coder-tools/next-feedback.vdu_8d6s/manifest.json`, SHA-256
`fa76bf163da5a0c3455b22eeb6c58089b234c38246f61ad405f4a10553b572a6`:
passed=false, models_evaluated=true, owned_containers_cleaned=true, two repairs started,
stop_reason=Two-repair development budget ended, no error/cleanup/guard/runtime error.

| Attempt | Development | Remaining reported failure | Tokens (completion / prompt / total) |
| --- | --- | --- | --- |
| Saved CODER-71 opening | 6/10 | keys, conservation, owner_isolation, sequential_properties | 1105 / 826 / 1931 |
| Repair 1 | 9/10 | conservation | 1033 / 1621 / 2654 |
| Repair 2 | 9/10 | rollback_interleaving | 1092 / 1491 / 2583 |

Both repairs reported zero cached tokens and no runtime error. Feedback improved the finite
score, but neither attempt passed the full development gate. No candidate held-sequence or
expanded identity check ran. The repair budget is spent; preserve its marker and every result.

Repair 1 labels a post-await decrement atomic without making it atomic. Repair 2 moves the
claim before suspension but restores the old absolute stock snapshot after failure, potentially
undoing another operation's successful allocation. For example: start at 8; claim 2 then 3,
leaving 3; the first operation fails, and setting the snapshot to 8 erases the second operation's
successful consumption. The correct remaining stock would be 5. The fix must return only the
failing operation's claim to current stock, rather than replace current state with old state.
This explanation is maintainer analysis, not new model-generated code or a qualified repair.

The NUL-separated identity still admits collisions because primitive strings may contain NUL:
(owner="a\u0000b", requestId="c") and (owner="a", requestId="b\u0000c") both encode as
"\u0000a\u0000b\u0000c\u0000". A delimiter is not collision-free merely because it is unusual.
The old fixed keys group does not cover this pair. Its passing result must not become a claim
that identity is fixed. The existing expanded audit already includes NUL inputs, but no saved
candidate expanded audit ran in CODER-72; do not claim its outcome in advance.

## Offline saved-byte audit

`audit_feedback_next.py` binds the exact CODER-72 receipt, opening lineage, each repair's
source/response/request/effective sampler and complete development reports. It uses the same
frozen independent verifier and Node worker, with a fresh trusted reference control. Replay
both saved candidates on the bound development sequence and require the recorded failures to
reproduce. Add one explicit two-pair NUL probe on reference and each candidate. No candidate
source is edited and no model engine, model file, API completion, held sequence or reviewer is
used. This does not consume a third repair or retroactively change CODER-72's score.

A successful audit receipt means the diagnosis was reproduced: the trusted reference passed,
both saved failures reproduced, the reference distinguished the NUL pairs, and both saved key
strategies collided. It does **not** mean either candidate passed. `candidate_qualified` and
`model_qualified` stay false, `models_evaluated` is false for this no-inference audit, and both
coding pauses remain required. Any unexpected report or unconfirmed witness blocks diagnostic
success. Original saved evidence and all old oracle/source files are preserved.

Use the existing real secret/source-version gates, worker lock, durable coder-73-once marker,
private network-free Node runtimes (512 MiB, 2 CPU each), read-only candidate/runner mounts and
verified owner cleanup. Retain the 40 GiB reserve plus 6 GiB headroom. No downloads, installs,
weight changes, paid APIs/CI, production writes or assistant changes. No 45 GiB shard rehash or
model loading is needed for this audit. Run under the bounded user service.

## Local validation

84 lab tests pass, including 11 new audit tests. Four new tests execute the unchanged Node VM
worker: the trusted reference distinguishes the NUL pair and passes interleaved rollback; the
controlled saved-key strategy collides and a controlled snapshot-rollback mutation fails the
same host assertion. These controlled local sources are not a substitute for the hash-bound
Fedora replay of the actual saved candidate. Other checks cover exact provenance, source/
response/sampler mismatch, unexpected reports, unconfirmed witnesses, read-only runtime
profile, no model loading/generation, cleanup/final guards and duplicate markers. No hosted CI
or Fedora audit result is claimed during preparation.

```bash
python3 -B -m unittest discover -s scripts/model-lab -p 'test_*.py' -q
python3 -B -u scripts/model-lab/audit_feedback_next.py --base "$HOME/llm-benchmark.r4fQz399"
```

After diagnosis, choose a separately declared next experiment using the remaining measured
gap. Do not repeatedly increase the repair budget or relabel disclosed examples as unseen.
CK-15/16/19 remain open; fresh tasks, repeated runs and independent review are still needed.

## Actual CODER-73 Fedora closure

The owner supplied `coder-tools/next-saved-audit.ftybt_z2/manifest.json`, SHA-256
`0fac6ab21e1359ce38615901064f836f828ce5f2002262e8a10e79a3c05b18ac`.
Passed/completed/diagnostic_verified and owned_containers_cleaned are true. Models_evaluated
is false, model_generations=0 and candidate_qualified=false; error_type, cleanup_error_type
and guard_error_type are null. The journal records reference pass, reference NUL collision=false,
both expected saved development failures, and NUL collision=true for each saved repair.
The service completed successfully. This closes the offline diagnosis, not model qualification.
Do not rerun the audit or either spent repair budget as the next step.

[CODING_REASONING_GUIDE.md](CODING_REASONING_GUIDE.md) captures the independently demonstrated
identity, suspension, rollback and pending-state lessons for a future prompt comparison.
It is human-authored disclosed development context, currently not connected to an entry point.
No new model-quality outcome or inference experiment is claimed by publishing it.
