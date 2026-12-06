#!/usr/bin/env python3
"""Combine probes (14) + judge (6) -> 0-20 per replicate; apply the pre-registered prune rule."""
import json
import os
import statistics

E = os.path.dirname(os.path.abspath(__file__))
rows = [l.rstrip("\n").split("\t") for l in open(f"{E}/map.tsv") if l.strip()]
judge = {}
for t in ("T1", "T2"):
    key = json.load(open(f"{E}/judge-key-{t}.json"))
    js = json.load(open(f"{E}/judge-{t}.json"))
    for label, rid in key.items():
        judge[rid] = js[label]

res = {}
for rid, task, cond, rep in rows:
    p = json.load(open(f"{E}/probes/{rid}.json"))
    j = judge[rid]
    probe = sum(p.values())
    js = j["correctness"] + j["conventions"] + j["scope"]
    res[rid] = dict(task=task, cond=cond, rep=rep, probe=probe, judge=js, total=probe + js,
                    failed=[k for k, v in p.items() if not v], note=j.get("note", ""))

med = {}
for t in ("T1", "T2"):
    for c in "ABC":
        xs = [r["total"] for r in res.values() if r["task"] == t and r["cond"] == c]
        med[(t, c)] = statistics.median(xs) if xs else None


def adopt(x, w):
    d = [med[(t, x)] - med[(t, w)] for t in ("T1", "T2")]
    return (d[0] >= 2 and d[1] > -2) or (d[1] >= 2 and d[0] > -2), d


W = "C"
log = []
for X in ("B", "A"):
    ok, d = adopt(X, W)
    log.append(f"{X} vs {W}: deltas T1={d[0]:+} T2={d[1]:+} -> {'ADOPT ' + X if ok else 'keep ' + W}")
    if ok:
        W = X
json.dump({"replicates": res, "medians": {f"{t}/{c}": v for (t, c), v in med.items()}, "rule_log": log, "winner": W},
          open(f"{E}/scorecard.json", "w"), indent=1)
for rid, r in sorted(res.items(), key=lambda x: (x[1]["task"], x[1]["cond"], x[1]["rep"])):
    print(f"{r['task']} {r['cond']} r{r['rep']} {rid} probe={r['probe']:2}/14 judge={r['judge']}/6 total={r['total']:2}  fail={r['failed']}  | {r['note']}")
print({f"{t}/{c}": v for (t, c), v in med.items()})
print("\n".join(log), "\nWINNER:", W)
