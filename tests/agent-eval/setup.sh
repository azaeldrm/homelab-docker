#!/bin/bash
# Build one single-commit snapshot repo per condition; trees differ only in AGENTS.md.
E="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC=/srv/homelab/docker
rm -rf "${E}/base" "${E}"/repo-* && mkdir -p "${E}/base" || exit 1
cd "${SRC}" || exit 1
git ls-files -co --exclude-standard | while read -r F; do [ -e "${F}" ] || [ -L "${F}" ] && echo "${F}"; done \
  | grep -vx 'AGENTS.md' | cpio -pdm --quiet "${E}/base" || exit 1
for C in A B C; do
  R="${E}/repo-${C}"
  cp -a "${E}/base" "${R}" || exit 1
  cp "${E}/conditions/${C}.AGENTS.md" "${R}/AGENTS.md"
  cd "${R}" || exit 1
  git init -q -b master && git add -A
  GIT_AUTHOR_DATE="2026-12-05T00:00:00Z" GIT_COMMITTER_DATE="2026-12-05T00:00:00Z" \
    git -c user.name=snap -c user.email=snap@localhost commit -qm snapshot || exit 1
  echo "repo-${C} $(git rev-parse --short HEAD)"
done
cd "${E}" && diff -rq --exclude=.git repo-A repo-B; diff -rq --exclude=.git repo-B repo-C
