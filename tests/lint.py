#!/usr/bin/env python3
"""Repo conventions as code. Run via ./lint.sh (or: python3 tests/lint.py [--no-compose]).

Every rule here replaces a line of prose that used to live in AGENTS.md. Each
violation has a stable key "RULE path[:detail]". Pre-existing violations are
grandfathered in tests/lint-baseline.txt; anything new fails, and a baseline entry
that no longer fires also fails (delete it: the baseline only shrinks).

Add --update-baseline to rewrite the baseline from the current tree (review the diff!).
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASELINE = os.path.join(ROOT, "tests", "lint-baseline.txt")
# Root agent instructions budget. The 2026-12-05 ablation (tests/agent-eval/) found the old
# 3.4 KB AGENTS.md scored no better than one line and forced doc-sync edits; grow this only with new eval evidence.
AGENTS_MD_MAX_BYTES = 512

# Top-level directories that are not service stacks.
NON_SERVICE_DIRS = {".github", ".githooks", "tests", "plans", ".pi", ".claude"}

VAR_RE = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)(:?[-?+][^}]*)?\}")
SECRETISH_RE = re.compile(r"^[A-Za-z0-9+/_=-]{32,}$")
PLACEHOLDER_RE = re.compile(r"your|change|example|placeholder|replace|xxx|secret-here", re.I)
BLOCK_SCALAR_RE = re.compile(r":\s*[|>][-+0-9]*\s*(#.*)?$")
FORBIDDEN_TRACKED = [
    (re.compile(r"(^|/)\.env(\.[^/]*)?$"), lambda p: not p.endswith(".env.example"), "secret env file"),
    (re.compile(r"\.(pem|key|crt|dump|sqlite|db)$"), lambda p: True, "key/cert/database file"),
]


def repo_files():
    out = subprocess.run(
        ["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout
    return sorted(p for p in out.splitlines() if os.path.isfile(os.path.join(ROOT, p)))


def read(path):
    with open(os.path.join(ROOT, path), encoding="utf-8", errors="replace") as fh:
        return fh.read()


def env_example_keys(stack):
    path = os.path.join(ROOT, stack, ".env.example")
    if not os.path.isfile(path):
        return None
    keys = {}
    for line in read(os.path.join(stack, ".env.example")).splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            keys[k.strip()] = v.strip().strip("'\"")
    return keys


def port_has_host_ip(spec):
    if isinstance(spec, dict):
        return bool(spec.get("host_ip"))
    s = str(spec).split("/")[0]
    if s.startswith("["):  # IPv6 literal
        return True
    # Split on ':' outside ${...}
    parts = re.split(r":(?![^{]*\})", s)
    return len(parts) >= 3


def check(files, compose_validate):
    v = set()
    stacks = sorted({p.split("/")[0] for p in files if "/" in p} - NON_SERVICE_DIRS)
    composes = {}

    # L001: every top-level directory is a stack with docker-compose.yml
    for s in stacks:
        f = f"{s}/docker-compose.yml"
        if f not in files:
            v.add(f"L001 {s}")
            continue
        try:
            composes[s] = yaml.safe_load(read(f)) or {}
        except yaml.YAMLError as e:
            v.add(f"C001 {f}:{str(e).splitlines()[0]}")

    for s, c in composes.items():
        services = c.get("services") or {}
        if not services:
            v.add(f"C001 {s}:no services")
        # C011: container name matches directory
        if s not in [sv.get("container_name") for sv in services.values() if isinstance(sv, dict)]:
            v.add(f"C011 {s}")
        for name, sv in services.items():
            if not isinstance(sv, dict):
                continue
            # C010: restart policy
            if sv.get("restart") != "unless-stopped":
                v.add(f"C010 {s}/{name}")
            # C012: published ports bound to a host IP (127.0.0.1, ${TAILSCALE_IP}, ...)
            for p in sv.get("ports") or []:
                if not port_has_host_ip(p):
                    v.add(f"C012 {s}/{name}:{p}")
            # C013: docker.sock mounted read-only
            for vol in sv.get("volumes") or []:
                txt = vol if isinstance(vol, str) else str(vol.get("source", ""))
                ro = (isinstance(vol, str) and vol.rstrip().endswith(":ro")) or (
                    isinstance(vol, dict) and vol.get("read_only")
                )
                if "docker.sock" in txt and not ro:
                    v.add(f"C013 {s}/{name}")
        # C014: cross-stack networks (named *-net) are external. Without `external: true`
        # compose silently creates "<stack>_caddy-net" and the service is unreachable.
        for n, cfg in (c.get("networks") or {}).items():
            if n.endswith("-net") and not (cfg or {}).get("external"):
                v.add(f"C014 {s}:{n}")
        # C015: every required ${VAR} in compose is documented in .env.example
        keys = env_example_keys(s)
        text = read(f"{s}/docker-compose.yml")
        for m in VAR_RE.finditer(text):
            var, mod = m.group(1), m.group(2) or ""
            if mod.startswith(("-", ":-", "+", ":+")):
                continue  # has a default; optional
            if keys is None or var not in keys:
                v.add(f"C015 {s}:{var}")

    for p in files:
        # Y001: YAML parses and uses 2-space indentation
        if p.endswith((".yml", ".yaml")):
            text = read(p)
            block = None  # indent of the key that opened a | or > block scalar
            for i, line in enumerate(text.splitlines(), 1):
                ind = len(line) - len(line.lstrip(" "))
                if block is not None:
                    if not line.strip() or ind > block:
                        continue
                    block = None
                if line.strip() and not line.lstrip().startswith("#"):
                    if BLOCK_SCALAR_RE.search(line):
                        block = ind
                    if ind % 2:
                        v.add(f"Y001 {p}:{i}")
                        break
                    if line.startswith("\t"):
                        v.add(f"Y001 {p}:{i}:tab")
                        break
        # E001/E003: .env.example keys uppercase; no secret-looking values
        if p.endswith(".env.example"):
            for i, line in enumerate(read(p).splitlines(), 1):
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, val = (x.strip() for x in line.split("=", 1))
                if not re.fullmatch(r"[A-Z][A-Z0-9_]*", k):
                    v.add(f"E001 {p}:{k}")
                if SECRETISH_RE.match(val.strip("'\"")) and not PLACEHOLDER_RE.search(val):
                    v.add(f"E003 {p}:{k}")
        # E002: never commit secrets, keys or database dumps
        for rx, extra, why in FORBIDDEN_TRACKED:
            if rx.search(p) and extra(p):
                v.add(f"E002 {p}")
        # S001/S002: shell scripts have a shebang; root scripts document Usage
        if p.endswith(".sh"):
            text = read(p)
            if not text.startswith("#!"):
                v.add(f"S001 {p}")
            if "/" not in p and "Usage:" not in "\n".join(text.splitlines()[:15]):
                v.add(f"S002 {p}")

    # D001/D002: agent text stays tiny; CLAUDE.md is a symlink to AGENTS.md
    agents = os.path.join(ROOT, "AGENTS.md")
    if "AGENTS.md" in files and os.path.getsize(agents) > AGENTS_MD_MAX_BYTES:
        v.add(f"D001 AGENTS.md:{os.path.getsize(agents)}B")
    claude = os.path.join(ROOT, "CLAUDE.md")
    if os.path.lexists(claude) and not (os.path.islink(claude) and os.readlink(claude) == "AGENTS.md"):
        v.add("D002 CLAUDE.md")

    if compose_validate:
        for s in composes:
            err = compose_config(s)
            if err:
                v.add(f"C002 {s}:{err}")
    return v


def compose_config(stack):
    """`docker compose config -q` on a temp copy with placeholder env, so it runs in a clean checkout."""
    if not shutil.which("docker"):
        return None
    src = os.path.join(ROOT, stack)
    with tempfile.TemporaryDirectory() as tmp:
        dst = os.path.join(tmp, stack)
        shutil.copytree(src, dst, ignore=shutil.ignore_patterns("data", "models", "backups", "*.dump", "node_modules"),
                        symlinks=True, ignore_dangling_symlinks=True)
        text = read(f"{stack}/docker-compose.yml")
        env = {m.group(1): "/tmp/lint" for m in VAR_RE.finditer(text)}
        env.update({k: v or "/tmp/lint" for k, v in (env_example_keys(stack) or {}).items()})
        for k in list(env):
            if k.endswith(("_IP", "_HOST_IP")):
                env[k] = "127.0.0.1"
            elif k.endswith("PORT"):
                env[k] = "1"
        envtext = "".join(f"{k}={val}\n" for k, val in env.items())
        c = yaml.safe_load(text) or {}
        for sv in (c.get("services") or {}).values():
            ef = (sv or {}).get("env_file") or []
            for e in [ef] if isinstance(ef, (str, dict)) else ef:
                path = e if isinstance(e, str) else e.get("path")
                full = os.path.join(dst, path)
                if path and not os.path.exists(full):
                    os.makedirs(os.path.dirname(full), exist_ok=True)
                    with open(full, "w") as fh:
                        fh.write(envtext)
        if not os.path.exists(os.path.join(dst, ".env")):
            with open(os.path.join(dst, ".env"), "w") as fh:
                fh.write(envtext)
        r = subprocess.run(["docker", "compose", "config", "-q"], cwd=dst, capture_output=True, text=True)
        if r.returncode:
            return (r.stderr.strip().splitlines() or ["failed"])[-1].replace(tmp, "")[:160]
    return None


DESCRIPTIONS = {
    "L001": "top-level dir has no docker-compose.yml (one service per dir)",
    "C001": "docker-compose.yml does not parse / has no services",
    "C002": "docker compose config rejects the stack",
    "C010": "service must use `restart: unless-stopped`",
    "C011": "a service's container_name must equal the stack directory name",
    "C012": "published port must bind a host IP: 127.0.0.1 (local), ${TAILSCALE_IP} (other node), ${MEDIA_IP}/${SERVER_IP} (LAN)",
    "C013": "docker.sock must be mounted :ro",
    "C014": "cross-stack networks (*-net: caddy-net, inference-net, media-net) must be `external: true`",
    "C015": "required ${VAR} in compose must be listed in <stack>/.env.example (or given a :-default)",
    "Y001": "YAML must use 2-space indentation (no tabs)",
    "E001": ".env.example keys must be UPPER_SNAKE_CASE",
    "E002": "never commit .env, keys, certs or database dumps (add to .gitignore)",
    "E003": ".env.example value looks like a real secret; use a placeholder like your-api-key",
    "D001": "AGENTS.md over budget: put rules in tests/lint.py, not prose (see AGENTS_MD_MAX_BYTES)",
    "D002": "CLAUDE.md must be a symlink to AGENTS.md",
    "S001": "shell script needs a shebang",
    "S002": "root-level script must document `Usage:` in its header comment",
}


def main():
    args = sys.argv[1:]
    found = check(repo_files(), compose_validate="--no-compose" not in args)
    if "--update-baseline" in args:
        with open(BASELINE, "w") as fh:
            fh.write("# Grandfathered violations of tests/lint.py. Fix one, then delete its line. Never add lines by hand.\n")
            fh.writelines(f"{k}\n" for k in sorted(found))
        print(f"baseline rewritten: {len(found)} entries")
        return 0
    base = set()
    if os.path.exists(BASELINE):
        base = {l.strip() for l in open(BASELINE) if l.strip() and not l.startswith("#")}
    if "--no-compose" in args:
        base = {b for b in base if not b.startswith("C002 ")}
    new, stale = sorted(found - base), sorted(base - found)
    for k in new:
        print(f"FAIL {k}\n     -> {DESCRIPTIONS.get(k[:4], '')}")
    for k in stale:
        print(f"STALE {k}\n     -> fixed! delete this line from tests/lint-baseline.txt")
    print(f"lint: {len(found)} violations, {len(base & found)} grandfathered, {len(new)} new, {len(stale)} stale")
    return 1 if new or stale else 0


if __name__ == "__main__":
    sys.exit(main())
