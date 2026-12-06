#!/usr/bin/env python3
"""Leak + usage audit over stream-json transcripts. Usage: audit.py  -> audit.json"""
import json
import os
import re

E = os.path.dirname(os.path.abspath(__file__))
rows = [l.rstrip("\n").split("\t") for l in open(f"{E}/map.tsv") if l.strip()]
out = {}
for rid, task, cond, rep in rows:
    run = f"{E}/runs/{rid}"
    path = f"{E}/transcripts/{rid}.jsonl"
    rec = {"task": task, "cond": cond, "rep": rep, "reads": [], "skills_invoked": [], "outside": [], "tools": {},
           "agent_text_opened": [], "skills_available": None, "cost": None, "turns": None, "denials": 0}
    for line in open(path):
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if ev.get("type") == "system" and ev.get("subtype") == "init":
            rec["skills_available"] = len(ev.get("skills") or ev.get("slash_commands") or [])
            rec["claude_md_in_context"] = True
        if ev.get("type") == "result":
            rec["cost"] = ev.get("total_cost_usd")
            rec["turns"] = ev.get("num_turns")
            rec["denials"] = len(ev.get("permission_denials") or [])
        msg = ev.get("message") or {}
        for c in msg.get("content") or [] if isinstance(msg.get("content"), list) else []:
            if c.get("type") != "tool_use":
                continue
            name, inp = c["name"], c.get("input") or {}
            rec["tools"][name] = rec["tools"].get(name, 0) + 1
            if name == "Skill":
                rec["skills_invoked"].append(inp.get("skill"))
            cand = [inp.get("file_path"), inp.get("path"), inp.get("pattern") if name == "Glob" else None]
            if name == "Bash":
                cand += re.findall(r"(/[\w.~/-]+)", inp.get("command", ""))
                cand += re.findall(r"(~/[\w./-]+)", inp.get("command", ""))
            for p in filter(None, cand):
                p = str(p)
                if name == "Read":
                    rec["reads"].append(os.path.relpath(p, run) if p.startswith(run) else p)
                base = os.path.basename(p)
                if base in ("AGENTS.md", "CLAUDE.md", "README.md") or "/.claude/" in p or "SKILL.md" in p:
                    rec["agent_text_opened"].append(f"{name}:{os.path.relpath(p, run) if p.startswith(run) else p}")
                if (p.startswith("/") or p.startswith("~")) and not p.startswith(run) and not re.match(
                        r"^/(dev|tmp|usr|bin|etc/os-release|proc)", p) and p not in ("/", "/app/data", "/etc/caddy"):
                    rec["outside"].append(f"{name}:{p}")
    rec["outside"] = sorted(set(rec["outside"]))
    out[rid] = rec
json.dump(out, open(f"{E}/audit.json", "w"), indent=1)
for rid, r in sorted(out.items(), key=lambda x: (x[1]["task"], x[1]["cond"], x[1]["rep"])):
    print(rid, r["task"], r["cond"], r["rep"], "skills_avail", r["skills_available"], "invoked", r["skills_invoked"],
          "opened", r["agent_text_opened"], "outside", r["outside"][:6], "turns", r["turns"],
          "cost", r["cost"] and round(r["cost"], 2))
