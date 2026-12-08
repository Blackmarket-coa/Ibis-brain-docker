# GitHub host regression gate

This workflow lets repository changes be checked while the Fedora operator is away. It runs the package-free host suite on GitHub-hosted Ubuntu 24.04 with Python 3.12 and 3.14 and Node 24.22.3. The Node release tag and official action metadata were verified before preparation. Action commits are pinned; resolved Python patch versions are recorded in each receipt.

No model weights, editor image, source-scanning tools or application dependencies are installed. No self-hosted runner, deployment step or Fedora connection is configured. Both server coding pauses and every pending Fedora/model readiness gate remain unchanged. This is host regression evidence, not a replacement for CODER-63's inspected Docker/component run, actual model evaluations, production testing or owner release authorization.

## Coverage and skips

`ci_gate.py` discovers `test_*.py` in this directory and checks the reviewed inventory in `ci-policy.json`. Every baseline test ID must remain present and unique. Additional tests are allowed and must pass. Removing or renaming a required test needs an explicit policy change for review; adding unrelated tests cannot hide a missing baseline. Discovery errors, an empty/incomplete run, failures, errors, expected failures and unexpected successes cannot produce a passed gate.

Only the fifteen named Aider-package skips and their exact reasons are allowed. They remain recorded individually. Any new skip or changed reason fails the gate. Installing the separately qualified package and passing those tests is allowed; the gate does not require them to stay skipped. These exemptions do not claim that a missing package or the Fedora editor image has been qualified by CI. Missing/wrong Node, an unsupported Python minor or a non-Linux host fails before test execution.

The gate fingerprints Python, JavaScript worker and JSON source/test/pin files before and after execution, ignoring Python bytecode caches. Changes during the run invalidate the receipt. This catches accidental coverage/source changes; it is not a security boundary against a pull request that also edits the workflow, policy or tests. Review those changes normally. The test runner and its own negative-policy controls are part of the discovered suite.

## Workflow and receipts

`.github/workflows/coder-tools.yml` runs on relevant pull requests, pushes to main and manual dispatch. It uses read-only repository permissions, credential-free checkout persistence, GitHub-hosted runners, a ten-minute job limit and cancellation of superseded CI jobs only. It does not use `pull_request_target`, repository secrets or the owner's server. Toolchain setup and artifact upload use GitHub/network services; package-free does not mean network-isolated infrastructure.

Each Python job retains a JSON receipt for 30 days and adds a scoped job summary. The receipt records the actual tested checkout SHA and separately the pull-request head, observed Python/Node versions, source and policy hashes, discovered/run test IDs, named skips, failure IDs and gate errors. It omits environment dumps, model requests and production data. Use both the job conclusion and receipt; artifact retention is not permanent. Scope flags describe this configured host-only job and do not independently attest server state.

From a compatible local checkout, the same gate can be exercised without installing packages:

```bash
python3 -B scripts/coder-tools/ci_gate.py --output /tmp/coder-host-receipt.json
```

The initial reviewed inventory is 239 tests, including eleven new gate tests. Local Python 3.12/Node 24.22.3 verification passed 224 tests with the fifteen explicit package skips. Python 3.14 and GitHub Actions outcomes require their own actual CI receipt. No CI result can silently close CK-15/16/19 or release server pause flags.

Pinned upstream action metadata:

- [Checkout](https://github.com/actions/checkout/blob/d23441a48e516b6c34aea4fa41551a30e30af803/action.yml)
- [Setup Python](https://github.com/actions/setup-python/blob/ece7cb06caefa5fff74198d8649806c4678c61a1/action.yml)
- [Setup Node](https://github.com/actions/setup-node/blob/249970729cb0ef3589644e2896645e5dc5ba9c38/action.yml)
- [Upload Artifact](https://github.com/actions/upload-artifact/blob/b7c566a772e6b6bfb58ed0dc250532a479d7789f/action.yml)
