# CODER-114 — New-model storage, compatibility and evaluation gate (preflight only)

Status: **PLAN / NOT EXECUTED**. Prepared 2026-12-15. This document is an audit and proposed bounded sequence, not proof that the Fedora host or any model was tested. Owner must authorize downloads and individual inference attempts separately.

## Why this gate exists

CODER-112's two Next source reports failed the exact citation/prediction protocol. The supplied CODER-113 receipt shows comparison_completed=true, passed=false, two model requests and valid cleanup, with zero protocol-valid cases for either Next or cached 30B. Keep original evidence and grades unchanged. Neither a larger reasoning model nor a nominal reasoning mode can be promoted on publisher benchmarks.

## Candidate sources (verify pinned revision, manifest and licensing before acquiring any bytes)

| Order | Intended role | Source | Quantization | Provisional disk bytes | Status |
| --- | --- | --- | --- | --- | --- |
| 1 | Independent review and behavior prediction | https://huggingface.co/bartowski/Nanbeige_Nanbeige4.3-33B-GGUF | Q4_K_M | ~20.8 GB (unverified exact object size) | metadata/CPU engine/template/terms check required |
| 2 | Coding author challenger | https://huggingface.co/ggml-org/Qwen4-35B-A3B-GGUF | Q4_K_M | ~32.9 GB (unverified exact object size) | needs new isolated compatible llama.cpp runtime |
| 3 | Reasoning alternative | https://huggingface.co/ggml-org/Qwen3.8-27B-GGUF | Q4_K_M | ~19.4 GB (unverified exact object size) | contingent on gaps after 1–2 |
| 4 | Cheap classifier / local guard challenger | https://huggingface.co/Nanbeige/Nanbeige4.3-3B-GGUF | Q8_0 | ~4.4 GB (unverified exact object size) | role-specific only |

Approximate values above are *not* authorization to download: use Hugging Face model revision, exact per-file byte count, file SHA-256/LFS oid, required shard list, effective terms/license and architecture/template metadata in a frozen acquisition manifest. Compute remaining filesystem space on the model destination itself, not root filesystem by assumption. For multi-shard or CDN-resume downloads validate each file and the complete final artifact; no destructive cleanup of any existing model.

## CODER-114 acceptance (no inference, no download)

1. Verify current SHA of the exact IBIS repo checkout and both pause files; worker lock, protected Fedora services and model-cache inventory are read-only.
2. Capture `df -B1` for exact destination filesystem, `findmnt -T`, `free -b`, `lscpu`, model directory sizes, exact existing Qwen Next/baseline/Hermes artifact inventory, existing engine image/build digest, and host kernel/architecture. Do not copy private paths or secrets into public evidence.
3. Confirm candidate immutable revision IDs, precise object sizes, checksums, licenses, supported GGUF architecture, tokenization, chat template, tools, reasoning flags and CPU ISA; flag uncertainties individually.
4. Calculate projected free bytes for **one candidate at a time**: actual available bytes minus outstanding downloaded bytes minus >=40 GiB reserve and >=6 GiB work headroom. Abort if insufficient; no auto-deleting old models, no downloading four at once.
5. Check compatibility using a separate *non-production* pinned and attested llama.cpp build or image. Preserve original engine, owner Hermes service and all existing model pins. Initial metadata inspection is offline; do not claim inference works until a separately authorized isolated load/smoke trial.
6. Freeze a comparative evaluation plan: identical two-source CODER-112/113 execution-verified questions, unchanged rubric and report citations, plus a *new unseen* independent holdout (clean controls + genuine defects, no answers in model packet), fresh context per case, no retries until specifically budgeted.
7. Record measured request count, protocol-valid count, all-fields-correct count, false positives, missed defects, verified citations, latency (prefill/generation/total), tokens/second, peak RSS, memory, and output cap/finish reason. Keep sampler, context/output limits, tool surface, and CPU thread budget explicit; if model requires different runtime/template, report configuration changes as a confound.
8. Exit with a signed/hash-bound manifest and `ready_to_acquire` or explicit blocker; qualification and deployment fields remain false. Require owner approval before CODER-115 acquisition.

## Order and safety

**First: Nanbeige 33B only after a green disk + license + runtime metadata gate.**  Then its own isolated smoke, then original fixed source predictions and fresh holdout. Qwen4 uses a *separate* pinned engine and must never silently replace existing production images. Qwen3.8 is a fallback only, and 3B is compared on smaller guard/classification tasks rather than treated as a general coder.

The two pauses, prior once markers, protected services, existing baseline and Next artifacts remain untouched. No automatic coding/review workers, restart, migration, production DB edit, deployment, training, external API spending, or secret/network exposure. All changes outside a documented isolated lab need additional explicit owner approval.

## Operator read-only starter check (does not run models or download)

```bash
set -eu
BASE="$HOME/llm-benchmark.r4fQz399"
printf 'Time UTC: '; date -u +%FT%TZ
printf '\nDestination disk / mount:\n'
df -B1 "$BASE"
findmnt -T "$BASE"
printf '\nMemory:\n'; free -b
printf '\nCPU:\n'; lscpu | grep -E '^(Architecture|CPU\(s\)|Model name|Socket\(s\)|Core\(s\) per socket|Flags):' | cut -c1-250
printf '\nModel directory sizes:\n'
du -sh "$BASE/models"/* 2>/dev/null || true
printf '\nGit revision:\n'
git -C "$HOME/Ibis-brain-docker" rev-parse HEAD 2>/dev/null || true
```

If checkout path differs, report the actual path; do not clone or move existing repositories simply to make the command work. The script is host inspection only and deliberately does not create the once marker or claim CODER-114 has passed.
