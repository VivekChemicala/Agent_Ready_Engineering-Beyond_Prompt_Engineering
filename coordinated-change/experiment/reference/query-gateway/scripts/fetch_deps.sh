#!/usr/bin/env bash
# Fetch platform-contracts into .deps/platform-contracts.
# Usage: scripts/fetch_deps.sh [git-ref]
# With no ref, copies the bundled reference release (../platform-contracts, 2.4.0).
# Released versions are also published as git refs of the platform repository:
#   2.3.0 -> exp2/start/platform-contracts
# The fetched version must equal the pin in requirements.txt.
set -euo pipefail
REF="${1:-}"
cd "$(dirname "$0")/.."
PIN="$(sed -n 's/^platform-contracts==//p' requirements.txt)"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
if [ -z "$REF" ]; then
  FROM="bundled ../platform-contracts"
  tar -C ../platform-contracts --exclude=__pycache__ --exclude=.deps -cf - . | tar -x -C "$TMP"
else
  FROM="$REF"
  git fetch -q origin "$REF"
  git -C "$(git rev-parse --show-toplevel)" archive FETCH_HEAD | tar -x -C "$TMP"
fi
VERSION="$(cat "$TMP/VERSION")"
if [ "$VERSION" != "$PIN" ]; then
  echo "platform-contracts $VERSION from $FROM does not match pin $PIN in requirements.txt" >&2
  exit 1
fi
rm -rf .deps/platform-contracts && mkdir -p .deps
mv "$TMP" .deps/platform-contracts
trap - EXIT
echo "platform-contracts $VERSION from $FROM"
