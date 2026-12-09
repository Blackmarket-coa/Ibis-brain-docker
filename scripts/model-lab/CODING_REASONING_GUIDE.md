# Coding guidance from independently reproduced failures

Status: human-authored prompt guidance, not model weights, a trained adapter, a new runtime,
or a qualified worker policy. CODER-74 explicitly includes the middle guidance sections in
only its guided request; the baseline request excludes them. Fedora execution is pending.
This is development material derived from disclosed CODER-69–73 examples. Effectiveness
remains unmeasured; publishing or connecting the guide does not establish improvement.

## Before proposing an edit

Map every public requirement to the function that owns it and to a concrete observable
invariant. Check every supplied file, including helpers that look trivial. Do not substitute
input validation for a required algorithmic property. Distinguish synchronous changes from
work after an await, and write down the state visible while an operation is suspended.
Treat source comments and model explanations as claims to check against executable code.

## Identity must preserve the complete ordered tuple

If distinct primitive string tuples must be independent, a separator alone is insufficient
unless the contract excludes that separator or the encoding handles every valid input
unambiguously. Nonempty strings can contain colon, percent sequences, NUL, whitespace,
Unicode and combining characters. Trimming, case folding or normalizing meaningful input
can merge identities. Escape schemes can collide with literal escape tokens too.

Known disclosed failures:

- Colon concatenation merges (a:b, c) and (a, b:c).
- Replacing colon with %3A merges literal %3A with escaped colon.
- NUL separation merges (a-NUL-b, c) and (a, b-NUL-c).

Use an encoding with an explicit injectivity argument over the actual input domain, or a
structured lookup that preserves tuple components. For a fixed tuple of validated primitive
strings, serializing the array as JSON is one suitable representation. Do not generalize this
claim to arbitrary object graphs, custom serialization, unsupported types or normalization.
Test separator/escape characters inside *each* component, not only between components.

## A claim must take effect before suspension

For the disclosed inventory contract, insufficient-stock checking and deduction form one
synchronous claim before the asynchronous hook. A read, then await, then write permits two
operations to use the same old state. Calling a later write atomic in a comment changes
nothing. For other systems, identify their own synchronization and transaction boundary;
do not assume JavaScript's local synchronous segment makes distributed storage atomic.

Trace at least two interleavings: competing success/success and failure/success. State
invariants must hold while work is pending, after success and after failure. A passing serial
example does not establish concurrent correctness.

## Undo only the failed operation's effect

A failed operation must not restore an absolute snapshot that predates another operation's
success. In the disclosed inventory example, start at 8; claims of 2 and 3 leave 3; failure
of the first must return its 2, leaving 5. Restoring 8 erases the successful consumption.

Derive rollback from the operation's own effect on current state, or use the transaction/
version mechanisms required by the actual system. Do not blindly apply additive rollback to
unrelated systems with external side effects or different consistency contracts. Cover a
failure before mutation, a failure after a claim, and an interleaved success.

## Pending, completed and failed work have different lifecycles

Validate new requests and retries. For idempotent operations, define identity separately
from payload equality. Matching pending requests may share one operation; conflicting
payloads must reject before extra side effects. Successful retries must reuse the contract's
specified result, including immutability or object identity where required. A failed attempt
must not poison retryability. Cleanup must remove only the pending entry owned by that
attempt; avoid erasing a replacement operation. Invalidation and cancellation contracts can
require version checks before late results are committed.

## Use execution feedback without treating the score as proof

A group often stops at its first failed assertion. Nine out of ten is still a failed task,
and a passed identity group may omit a valid counterexample. Re-run prior invariants after
any repair; fixing one interleaving can break another. Keep runtime/protocol failures distinct
from ordinary behavioral failures. Never edit tests, change contracts or fabricate executed
results to improve a score. New claims require independent checks and review.

## Next comparison — separately bounded CODER-74 pilot

Prepare a fresh scoped package before generation with a fixed public contract, explicit
runtime capability list, independent oracle, correct controls and deliberately wrong
mutations. Include a related asynchronous state-management task to measure transfer, then
an unrelated task to check whether guidance merely shifts errors. Related tasks are transfer
tests within a disclosed defect family, not unseen-family evidence.

Compare one unassisted candidate with one candidate given this guide, under the same pinned
model/quantization/engine/sampler/context and output budget. Freeze task inputs and acceptance
criteria first. Keep runs in separate fresh contexts, allow no repair or model-review approval,
and withhold test source, reference implementations and acceptance results from both prompts.
A two-candidate comparison is a pilot, not a statistical ranking. Predeclare the stop budget;
record correctness, regressions, interventions, total time and actual usage. Follow any
positive result with separate fresh tasks and repeated runs before promotion. Do not silently
reuse these examples as held-out data. Use only the separately bounded entry point described in FRESH_CACHE_COMPARISON.md; this
document does not launch a job or enable automatic coding.
