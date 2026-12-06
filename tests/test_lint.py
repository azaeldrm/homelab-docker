#!/usr/bin/env python3
"""Mutation tests: each rule in tests/lint.py must fire on a known-bad stack and stay quiet on a good one."""
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lint  # noqa: E402

GOOD = """\
services:
  app:
    image: nginx:1.27
    container_name: app
    restart: unless-stopped
    ports:
      - "127.0.0.1:8080:80"
      - "${TAILSCALE_IP}:8081:80"
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
    environment:
      - TOKEN=${APP_TOKEN}
      - OPT=${OPTIONAL:-x}
    networks:
      - caddy-net

networks:
  caddy-net:
    external: true
"""
GOOD_ENV = "# ─── App ───\nAPP_TOKEN=your-app-token\nTAILSCALE_IP=100.64.0.1\n"


class LintRules(unittest.TestCase):
    def run_lint(self, files):
        with tempfile.TemporaryDirectory() as root:
            for path, text in files.items():
                full = os.path.join(root, path)
                os.makedirs(os.path.dirname(full), exist_ok=True)
                with open(full, "w") as fh:
                    fh.write(text)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            old = lint.ROOT
            lint.ROOT = root
            try:
                return lint.check(lint.repo_files(), compose_validate=False)
            finally:
                lint.ROOT = old

    def stack(self, compose=GOOD, env=GOOD_ENV, **extra):
        files = {"app/docker-compose.yml": compose, "app/.env.example": env}
        files.update(extra)
        return self.run_lint(files)

    def assertFires(self, rule, found):
        self.assertTrue(any(k.startswith(rule) for k in found), f"{rule} did not fire: {sorted(found)}")

    def test_good_stack_is_clean(self):
        self.assertEqual(self.stack(), set())

    def test_C010_restart(self):
        self.assertFires("C010", self.stack(GOOD.replace("unless-stopped", "always")))

    def test_C011_container_name(self):
        self.assertFires("C011", self.stack(GOOD.replace("container_name: app", "container_name: other")))

    def test_C012_unbound_port(self):
        self.assertFires("C012", self.stack(GOOD.replace('"127.0.0.1:8080:80"', '"8080:80"')))

    def test_C013_docker_sock_rw(self):
        self.assertFires("C013", self.stack(GOOD.replace("docker.sock:ro", "docker.sock")))

    def test_C014_shared_net_not_external(self):
        self.assertFires("C014", self.stack(GOOD.replace("    external: true\n", "    driver: bridge\n")))

    def test_C015_undocumented_var(self):
        self.assertFires("C015", self.stack(env="TAILSCALE_IP=100.64.0.1\n"))
        self.assertFires("C015", self.run_lint({"app/docker-compose.yml": GOOD}))  # no .env.example at all

    def test_Y001_indent(self):
        self.assertFires("Y001", self.stack(GOOD.replace("  app:\n", "   app:\n")))

    def test_Y001_ignores_block_scalars(self):
        yml = "a: |\n   odd indent inside a literal block\nb: 1\n"
        self.assertEqual(self.stack(**{"app/x.yml": yml}), set())

    def test_E001_lowercase_env_key(self):
        self.assertFires("E001", self.stack(env=GOOD_ENV + "lower_key=x\n"))

    def test_E002_committed_secrets(self):
        self.assertFires("E002", self.stack(**{"app/.env": "X=1\n"}))
        self.assertFires("E002", self.stack(**{"app/backups/db.dump": "x"}))

    def test_E003_real_secret_in_example(self):
        self.assertFires("E003", self.stack(env=GOOD_ENV + "KEY=aB3dE5fG7hJ9kL1mN3pQ5rS7tU9vW1xY3z\n"))
        self.assertEqual(self.stack(env=GOOD_ENV + "KEY=your-very-long-api-key-placeholder-here\n"), set())

    def test_L001_dir_without_compose(self):
        self.assertFires("L001", self.stack(**{"stray/notes.txt": "x"}))

    def test_S001_S002_scripts(self):
        self.assertFires("S001", self.stack(**{"app/run.sh": "echo hi\n"}))
        self.assertFires("S002", self.stack(**{"tool.sh": "#!/bin/bash\necho hi\n"}))
        self.assertEqual(self.stack(**{"tool.sh": "#!/bin/bash\n# Usage: ./tool.sh <x>\n"}), set())

    def test_D001_agents_md_budget(self):
        self.assertFires("D001", self.stack(**{"AGENTS.md": "x" * 600}))
        self.assertEqual(self.stack(**{"AGENTS.md": "Run ./lint.sh\n"}), set())

    def test_D002_claude_md_symlink(self):
        self.assertFires("D002", self.stack(**{"CLAUDE.md": "separate copy\n"}))


if __name__ == "__main__":
    unittest.main()
