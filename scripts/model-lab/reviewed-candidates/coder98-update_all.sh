#!/bin/bash
# Exit 64 if any argument is provided
if [ $# -gt 0 ]; then
    exit 64
fi

# Determine repository root from script location
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

# Change to repository root
cd "$REPO_ROOT" || exit 1

# Run build; if it fails, return its exit status without running up
set +e
docker compose build --parallel
BUILD_EXIT=$?
set -e

if [ $BUILD_EXIT -ne 0 ]; then
    exit $BUILD_EXIT
fi

# Run up only if build succeeds
docker compose up -d
exit $?
