#!/bin/bash
# Run every repo check: conventions lint, compose validation, shell checks and tests.
# Usage: ./lint.sh            # full run (needs docker for compose validation + shellcheck)
#        ./lint.sh --fast     # skip docker-backed checks
# CI (.github/workflows/lint.yml) and .githooks/pre-commit run this same script.

BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "${BASE_DIR}" || exit 1
FAST="${1:-}"
STATUS=0
SHELLCHECK_IMAGE="koalaman/shellcheck:v0.10.0"

step() { echo; echo "── $1"; }

step "conventions + compose (tests/lint.py)"
if [ "${FAST}" = "--fast" ]; then
  python3 tests/lint.py --no-compose || STATUS=1
else
  python3 tests/lint.py || STATUS=1
fi

step "lint rule tests (tests/test_lint.py)"
python3 tests/test_lint.py -q 2>&1 | tail -3 || STATUS=1
python3 tests/test_lint.py -q > /dev/null 2>&1 || STATUS=1

step "manage-container.sh behavior"
bash tests/test_manage_container.sh | grep -v '^ok' || true
bash tests/test_manage_container.sh > /dev/null 2>&1 || STATUS=1

step "shell syntax + shellcheck"
mapfile -t SCRIPTS < <(git ls-files -co --exclude-standard '*.sh')
for S in "${SCRIPTS[@]}"; do
  [ -f "${S}" ] || continue
  bash -n "${S}" || STATUS=1
done
# Root scripts + tests are held to shellcheck; vendored container entrypoints are not.
mapfile -t CHECKED < <(printf '%s\n' "${SCRIPTS[@]}" | grep -E '^[^/]+\.sh$|^tests/')
if command -v shellcheck > /dev/null; then
  shellcheck -S warning "${CHECKED[@]}" || STATUS=1
elif [ "${FAST}" != "--fast" ] && command -v docker > /dev/null; then
  docker run --rm -v "${BASE_DIR}:/mnt:ro" -w /mnt "${SHELLCHECK_IMAGE}" -S warning "${CHECKED[@]}" || STATUS=1
else
  echo "shellcheck unavailable; skipped"
fi

echo
[ "${STATUS}" -eq 0 ] && echo "lint.sh: PASS" || echo "lint.sh: FAIL"
exit "${STATUS}"
