#!/data/data/com.termux/files/usr/bin/env bash
# Run the CRU Guard test suite.
#
# Usage: bash tests/run_tests.sh
#
# The suite is fully isolated: it never touches ~/.everbloom/firewall.

set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT" || exit 1

PYTHON="${PREFIX:-/data/data/com.termux/files/usr}/bin/python3"
if ! command -v "$PYTHON" >/dev/null 2>&1; then
  PYTHON="python3"
fi

echo "=============================================="
echo " CRU Guard — Everbloom Firewall test suite"
echo "=============================================="
echo

echo "[1/4] Syntax check (python)"
if ! "$PYTHON" -m py_compile src/everbloom_firewall/*.py tests/*.py; then
  echo "FAILED: python syntax errors"
  exit 1
fi
echo "      OK"
echo

echo "[2/4] Shell syntax check"
if ! bash -n cruguard install.sh uninstall.sh; then
  echo "FAILED: shell syntax errors"
  exit 1
fi
echo "      OK"
echo

echo "[3/4] Unit + integration tests"
"$PYTHON" -m unittest discover -s tests -v -p 'test_*.py'
STATUS=$?

echo
echo "[4/4] Live Gum terminal tests (pseudo-terminal)"
"$PYTHON" -m unittest discover -s tests -v -p 'verify_*.py'
GUM_STATUS=$?
if [ "$GUM_STATUS" -ne 0 ]; then
  STATUS="$GUM_STATUS"
fi

echo
if [ "$STATUS" -eq 0 ]; then
  echo "=============================================="
  echo " ALL TESTS PASSED"
  echo "=============================================="
else
  echo "=============================================="
  echo " TESTS FAILED (exit $STATUS)"
  echo "=============================================="
fi
exit "$STATUS"
