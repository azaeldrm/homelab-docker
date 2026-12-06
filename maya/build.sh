#!/bin/bash
# Build maya:<version> from the pinned upstream tag, at the lowest CPU/IO priority (the legacy builder honours the resource caps for RUN steps, BuildKit does not).
# Usage: ./build.sh [version]     default: MAYA_VERSION from .env.  Source: the Project Maya release checkout of that tag.
set -eu
BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VERSION="${1:-$(grep -E '^MAYA_VERSION=' "${BASE_DIR}/.env" | cut -d= -f2)}"
SRC="${MAYA_SRC:-/srv/code/benchmarks/.scratch/maya-src-${VERSION}}"
[ -d "${SRC}" ] || { echo "no source checkout at ${SRC} (set MAYA_SRC)" >&2; exit 1; }
CTX="$(mktemp -d)"; trap 'rm -rf "${CTX}"' EXIT
(cd "${SRC}" && tar --exclude=.git -cf - .) | tar -xf - -C "${CTX}"
cp "${BASE_DIR}/build/Dockerfile.maya" "${CTX}/Dockerfile"; cp "${BASE_DIR}/build/docker-entrypoint.sh" "${BASE_DIR}/build/docker-build-engine.py" "${CTX}/"
DOCKER_BUILDKIT=0 nice -n 19 ionice -c3 docker build -t "maya:${VERSION}" -f "${CTX}/Dockerfile" \
  --cpu-shares 64 --cpu-quota 400000 --cpu-period 100000 --memory 14g --memory-swap 14g --build-arg BUILD_JOBS=4 "${CTX}"
