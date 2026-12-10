# CODER-76/77: offline answer audit and explicit framing compatibility

## Actual CODER-75 result

Receipt `coder-tools/next-native-navigation.9ssykrcy/manifest.json`, SHA-256
`7dc3dd66e71978fb4bc8b4c8761d1874877a0909d0a2b504b9ac0b8721e425a4`:
passed=false, active_phase=python-present, native_navigation_passed=false, models_evaluated=true,
three requests/three responses with usage, owned cleanup=true, error_type=JSONDecodeError,
no cleanup or final-guard error and no completed case. Later cases did not run.

The first two captured turns contain genuine native find_symbol, search_source and
find_referencing_symbols calls. Tool history supplies the exact Python body, cross-file
caller and revision-bound search. The final inner JSON has the right fields but is wrapped
in a single Markdown json fence. Completion usage was 56/36/81 across the three turns (173
in total), below each 768-token cap. This captured failure concerns final-output framing;
it is not evidence that native calls failed or that this answer invented its body/caller.

CODER-75 required raw JSON and correctly rejected this format. Preserve its failed receipt
and spent marker. The new compatibility profile below does not retroactively pass that trial
or relax semantic source grounding.

## Narrow decoder and saved-byte audit (CODER-76)

navigation_answer.py accepts one plain JSON object or exactly one complete, lowercase json
fence containing one JSON object. Only ASCII whitespace outside it may be removed. Reject
surrounding prose, unlabeled/wrong-language/incomplete/multiple fences, trailing data,
non-object roots, duplicate fields, nonstandard constants, oversized answers, tool-call turns,
wrong roles and truncation. Never extract arbitrary braces, execute text, invent fields or
repair values. Keep decoded string values exactly, including escaped newlines, whitespace
and Unicode. The raw answer bound is 4000 bytes.

The decoded choice still passes the unchanged schema/body/caller/native-history checker and
source-authority history validation. Framing cannot excuse fabricated source, wrong paths,
missing retrieval, extra fields or mismatched search provenance. Track raw_json_only_compliant
separately and retain original response bytes.

audit_navigation_answer.py binds the exact failed root/lineage, three requests/responses/
slot profiles, native call IDs/history, context continuity, source-policy/scan binding,
approved raw fixture bytes and exact search excerpts. Reproduce JSONDecodeError, then require
the decoded saved Python-present answer to pass the unchanged semantic/evidence checks.
No inference, container, source edit or installation is needed. An offline pass alone does
not qualify all four cases. A standalone audit exists, but the combined job executes this
same audit inline before model inspection/loading; no separate audit service or receipt-copy
round trip is needed.

## Corrected native profile (CODER-77), gated on that audit

qualify_framed_navigation.py first performs the saved-byte audit. Failure stops before a new
model environment, trial marker or request. On success, recheck all four known Python and
TypeScript present/absent cases in fresh contexts. Request construction, model/weights/engine/
sampler/seed, tools, source authority, argument validation, context and output/round/call
limits are unchanged from CODER-75. Only final-answer framing and experiment bookkeeping
change. No prior answer, test feedback or new prompt example enters the model requests.

At most six protocol rounds and eight tool calls per case, four cases, 24 total requests and
768 tokens per request, under the existing 45-minute internal/50-minute outer budget. These
are tool round trips, with no coding repairs, reviewer, retry, fallback or seed sweep. Keep
coder-75-once; use new coder-77-once. The inline offline audit does not create a separate
coder-76-once marker. Preserve all prior failures and budgets.

Per-case final_framing and overall all_raw_json_only_compliant keep normalized acceptance
separate from raw instruction compliance. Store original responses and the complete saved
case audit binding, then check that binding again at closure. No old receipt is rewritten.

A pass concerns this explicit profile's four known read-only navigation/search cases only.
It does not qualify editing, a test-execution tool, reviewing, unseen tasks, broad coding or
this model's active-withdrawal/adversarial acceptance. Both pauses and CK-15/16/19 remain open.

Retain the existing worker lock, source/secret checks, 40 GiB reserve plus 6 GiB headroom,
128 GiB available RAM before the 96 GiB engine, 16 physical CPUs, private HTTP namespace,
no published ports, read-only model/source/runner mounts, non-root offline Serena and owned
cleanup/final guards. No model/image/package download, guide adoption, weight change, worker
enablement or production/assistant change.

## Validation and one server job

All 129 local lab tests pass (14 new). They cover strict framing acceptance/rejection,
value preservation, source provenance, original failure reproduction, unchanged semantic
checks, native turn-context replay, unchanged requests/engine/case runner, offline failure
before model activity and preserved budgets. A controlled fixture drives the corrected
native loop through three turns and a fenced final answer using the actual semantic/search
validators. These fixtures are not a real Fedora/Next result. No hosted CI is requested or
claimed; actual server outcomes remain pending.

```bash
python3 -B -m unittest discover -s scripts/model-lab -p 'test_*.py' -q
python3 -B -u scripts/model-lab/qualify_framed_navigation.py --base "$HOME/llm-benchmark.r4fQz399"
```

Do not separately run the standalone audit as a routine prerequisite; the combined entry
point includes it. The previous raw-JSON profile and failed record remain unchanged.
