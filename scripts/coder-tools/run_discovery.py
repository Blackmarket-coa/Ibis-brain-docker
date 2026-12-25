"""Operator-run or timer-run discovery; no privileged actions, no inference."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from followups import create_followup
from development_agent.discovery import PublicGitHub, intake, require
from development_agent.prepared import strict_json


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--intake", action="store_true", help="create approved paused followups")
    args = parser.parse_args()
    os.umask(0o077)
    base = (Path.home() / "llm-benchmark.r4fQz399").resolve(strict=True)
    root = base / "development-discovery"
    require(not root.is_symlink() and root.is_dir() and root.stat().st_uid == os.getuid()
            and root.stat().st_mode & 0o077 == 0, "private approved discovery directory required")
    config = root / "config.json"
    require(not config.is_symlink() and config.is_file() and config.stat().st_uid == os.getuid()
            and config.stat().st_mode & 0o077 == 0 and config.stat().st_size <= 16384,
            "private approved discovery config required")
    require(os.getuid() != 0, "non-root operator required")
    with (root / "discovery.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if (root / "PAUSED").exists():
            print(json.dumps({"state": "paused", "new_tasks": 0}))
            return
        if args.intake:
            require((root / "INTAKE_ENABLED").is_file(), "explicit owner intake enablement required")
        raw = config.read_bytes()
        def permitted():
            return ((root / "INTAKE_ENABLED").is_file()
                    and not (root / "PAUSED").exists()
                    and not config.is_symlink() and config.read_bytes() == raw)
        result = intake(strict_json(raw), PublicGitHub(),
                        base / "owner-console/owner.sqlite",
                        base / "ibis-ledger-setup.cE1ExqRG/service/sources.json",
                        create_followup, write=args.intake, permitted=permitted)
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
