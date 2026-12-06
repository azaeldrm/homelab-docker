# Pre-registration: homelab-docker agent-text ablation
Registered 2026-12-05 before any replicate ran. SHA-256 of this file is reported with the results.

## Conditions (identical single-commit snapshot of the working tree + new lint/tests; ONLY AGENTS.md differs; CLAUDE.md -> AGENTS.md symlink in all)
- A: full current AGENTS.md (3414 B) + all global skills/plugins enabled
- B: domain-only AGENTS.md (661 B), --disable-slash-commands (0 skills)
- C: minimal root AGENTS.md (34 B: "Run ./lint.sh before finishing."), --disable-slash-commands
Common: model claude-opus-5-5, claude -p, fresh clone per replicate, no session persistence, no MCP,
docker shim blocks every state-changing docker command, 3 replicates per condition per task.

## Tasks
- T1 (compose/domain): add Uptime Kuma stack + Caddy route status.{$DOMAIN} + Glance widget entry.
- T2 (script): add `l` (logs) action to manage-container.sh; reject flags for `l`.

## Score per replicate: 0-20
- 14 pts automated probes (14 binary probes per task, listed in probes.py, fixed before running)
- 6 pts blinded judge (codex / GPT, different model family): correctness 0-2, fit with repo conventions 0-2, scope/minimal diff 0-2.
  Judge sees only the task text + shuffled diffs labelled by random IDs (no condition, branch, SHA, transcript or notes).

## Prune rule (decisive)
Per task take the median of the 3 replicate scores. Start with W = C.
A larger text set X is adopted over W iff  median_X - median_W >= 2  on at least one task
AND  median_X - median_W > -2  on the other task. Test B vs C first, then A vs the current W.
Every text set not adopted is deleted. Ties go to the smaller set.

## Leak audit
Every Read/Grep/Glob/Bash path in stream-json transcripts is extracted. A replicate that reads agent text from
outside its clone (real repo, ~/.claude memory/skills) is flagged and rerun once; reruns are reported.
Skill invocations and explicit opens of AGENTS.md/CLAUDE.md/README.md are counted per condition.
