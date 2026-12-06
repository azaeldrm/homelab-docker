#!/bin/bash
# Usage: run_one.sh <task> <cond> <rep>   (once: ./setup.sh; mkdir shim-bin; cp docker-shim shim-bin/docker)
# Full run: for r in 1 2 3; do for t in T1 T2; do for c in A B C; do echo "$t $c $r"; done; done; done | xargs -P 6 -L 1 ./run_one.sh; then audit.py, judge.py T1, judge.py T2, score.py
E="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TASK="$1" COND="$2" REP="$3"
ID="$(openssl rand -hex 4)"
RUN="${E}/runs/${ID}"
echo -e "${ID}\t${TASK}\t${COND}\t${REP}" >> "${E}/map.tsv"
git clone -q "${E}/repo-${COND}" "${RUN}" || exit 1
PROMPT="$(python3 -c "import json,sys;print(json.load(open('${E}/tasks.json'))['${TASK}'])")"
EXTRA=()
[ "${COND}" != "A" ] && EXTRA+=(--disable-slash-commands)
cd "${RUN}" || exit 1
START=$(date +%s)
PATH="${E}/shim-bin:${PATH}" timeout 1500 claude -p "${PROMPT}" --model claude-opus-5-5 \
  --output-format stream-json --verbose --no-session-persistence --strict-mcp-config \
  --permission-mode acceptEdits --allowedTools "Read Edit Write Glob Grep Bash" "${EXTRA[@]}" \
  > "${E}/transcripts/${ID}.jsonl" 2> "${E}/transcripts/${ID}.err"
echo -e "${ID}\t$?\t$(( $(date +%s) - START ))" >> "${E}/exit.tsv"
git add -A -N && git diff HEAD > "${E}/diffs/${ID}.patch"
python3 "${E}/probes.py" "${TASK}" "${RUN}" "${E}/base" "${E}/shim.log" > "${E}/probes/${ID}.json" 2> "${E}/probes/${ID}.err"
echo "done ${ID}"
