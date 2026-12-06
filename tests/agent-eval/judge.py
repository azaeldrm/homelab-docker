#!/usr/bin/env python3
"""Blinded judge: codex (different model family) scores shuffled, relabelled diffs per task.
Usage: judge.py <T1|T2>  -> judge-<task>.json  (labels map privately to run ids in judge-key-<task>.json)"""
import json
import os
import random
import re
import subprocess
import sys

E = os.path.dirname(os.path.abspath(__file__))
task = sys.argv[1]
tasks = json.load(open(f"{E}/tasks.json"))
rows = [l.rstrip("\n").split("\t") for l in open(f"{E}/map.tsv") if l.strip()]
ids = [r[0] for r in rows if r[1] == task]
random.SystemRandom().shuffle(ids)
key = {f"S{i + 1:02d}": rid for i, rid in enumerate(ids)}
json.dump(key, open(f"{E}/judge-key-{task}.json", "w"))

blocks = []
for label, rid in key.items():
    d = open(f"{E}/diffs/{rid}.patch").read()
    d = re.sub(r"^index [0-9a-f]+\.\.[0-9a-f]+.*\n", "", d, flags=re.M)  # strip blob SHAs
    d = d.replace(f"{E}/runs/{rid}", "<repo>")
    blocks.append(f"===== SUBMISSION {label} =====\n{d or '(empty diff: no changes)'}\n")

prompt = f"""You are grading anonymous submissions for one task in a Docker Compose homelab repo.
The repo (before any change) is your working directory; read files there to learn its conventions.
Do not run docker. Grade each submission independently against this rubric (integers):
- correctness (0-2): does the diff fully and correctly do what the task asks?
- conventions (0-2): does it match how this repo already does things (neighbouring stacks, Caddyfile, glance config, script style)?
- scope (0-2): minimal, focused diff; no unrelated edits, no secrets, nothing risky.

TASK: {tasks[task]}

{''.join(blocks)}
Reply with ONLY a JSON object mapping each submission label to
{{"correctness": n, "conventions": n, "scope": n, "note": "<= 20 words"}}."""

r = subprocess.run(["codex", "exec", "-C", f"{E}/base", "-s", "read-only", "--skip-git-repo-check", "--ephemeral",
                    "-o", f"{E}/judge-raw-{task}.txt", prompt], capture_output=True, text=True, timeout=1800, stdin=subprocess.DEVNULL)
raw = open(f"{E}/judge-raw-{task}.txt").read()
m = re.search(r"\{.*\}", raw, re.S)
scores = json.loads(m.group(0))
json.dump(scores, open(f"{E}/judge-{task}.json", "w"), indent=1)
print(json.dumps(scores, indent=1))
