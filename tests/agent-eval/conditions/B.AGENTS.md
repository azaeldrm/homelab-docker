# Homelab Docker

These stacks are live. Don't start, stop, restart or pull them (`mc`, `docker compose up/down/pull`) unless the user asks; verify changes with `./lint.sh` instead.

- `mc` is the user's shell alias for `./manage-container.sh`; it is not defined in your shell.
- Two nodes: **homelab** runs Caddy and the web apps; **compute** runs GPU inference. Apps reach compute over Tailscale (`${TAILSCALE_IP}`), not a shared Docker network. Caddy runs only on homelab and routes `*.compute.{$DOMAIN}` to compute.
- `./lint.sh` enforces the conventions. `tests/lint-baseline.txt` grandfathers old violations: delete a line when you fix it, never add one.
