#!/bin/bash
# Behavioral tests for manage-container.sh using a stub `docker` that only records calls.
# Usage: tests/test_manage_container.sh
# Nothing here touches real containers.

BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TMP="$(mktemp -d)" || exit 1
trap 'rm -rf "${TMP}"' EXIT

# Fake repo: a copy of the script plus one stack, and a stub docker on PATH.
cp "${BASE_DIR}/manage-container.sh" "${TMP}/" || exit 1
mkdir -p "${TMP}/demo" "${TMP}/nocompose" "${TMP}/bin" || exit 1
touch "${TMP}/demo/docker-compose.yml"
cat > "${TMP}/bin/docker" <<'EOF'
#!/bin/bash
echo "$(basename "$PWD"): docker $*" >> "${DOCKER_LOG}"
EOF
chmod +x "${TMP}/bin/docker"
export PATH="${TMP}/bin:${PATH}" DOCKER_LOG="${TMP}/docker.log"

FAILS=0
# expect <description> <expected exit> <expected docker calls, ; separated> -- <args...>
expect() {
  local DESC="$1" WANT_RC="$2" WANT_CALLS="$3"
  shift 4
  : > "${DOCKER_LOG}"
  "${TMP}/manage-container.sh" "$@" > "${TMP}/out" 2>&1
  local RC=$?
  local GOT_CALLS
  GOT_CALLS="$(paste -sd ';' "${DOCKER_LOG}")"
  if [ "${RC}" != "${WANT_RC}" ] || [ "${GOT_CALLS}" != "${WANT_CALLS}" ]; then
    echo "FAIL ${DESC}: rc=${RC} (want ${WANT_RC}) calls='${GOT_CALLS}' (want '${WANT_CALLS}')"
    sed 's/^/     /' "${TMP}/out"
    FAILS=$((FAILS + 1))
  else
    echo "ok   ${DESC}"
  fi
}

expect "no args -> usage"            1 "" --
expect "bad action"                  1 "" -- demo x
expect "bad flag"                    1 "" -- demo u z
expect "too many args"               1 "" -- demo u p extra
expect "missing stack"               1 "" -- nope u
expect "stack without compose"       1 "" -- nocompose u
expect "up"                          0 "demo: docker compose up -d" -- demo u
expect "up, trailing slash"          0 "demo: docker compose up -d" -- demo/ u
expect "up pull"                     0 "demo: docker compose pull --policy always;demo: docker compose up -d" -- demo u p
expect "up build"                    0 "demo: docker compose build --no-cache;demo: docker compose up -d" -- demo u b
expect "up pull+build"               0 "demo: docker compose pull --policy always;demo: docker compose build --no-cache;demo: docker compose up -d" -- demo u pb
expect "down"                        0 "demo: docker compose down" -- demo d
expect "restart = down then up"      0 "demo: docker compose down;demo: docker compose up -d" -- demo r
expect "restart build"               0 "demo: docker compose down;demo: docker compose up -d --build" -- demo r b
expect "restart pull"                0 "demo: docker compose pull --policy always;demo: docker compose down;demo: docker compose up -d" -- demo r p

[ "${FAILS}" -eq 0 ] || { echo "${FAILS} failure(s)"; exit 1; }
echo "manage-container: all passed"
