#!/usr/bin/env bash
# Native sanctuary reconstruction; the house remains available through run-mac.sh.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
exec bash "$ROOT/run-mac.sh" -Lagina "$@"
