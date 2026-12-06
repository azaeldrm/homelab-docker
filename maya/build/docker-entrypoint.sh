#!/bin/sh
# Maya benchmark container. Two modes:
#   (no args)   serve: start Maya's server with the config named by CONFIG (a JSON file on the /data volume, written by `setup`), on PORT.
#   setup ARGS  run `maya.py --setup --yes --no-start --plain ARGS`, then copy the config it wrote (maya-<quant>.json) to /data/config/. Needs the GPUs.
set -e
cd /opt/maya || exit 1
mkdir -p /data/config
if [ "$1" = "setup" ]; then
  shift
  .venv/bin/python maya.py --setup --yes --no-start --plain "$@"
  for f in /opt/maya/maya-*.json; do [ -f "$f" ] && cp -f "$f" /data/config/ && echo "config: /data/config/$(basename "$f")"; done
  exit 0
fi
[ -n "$CONFIG" ] && [ -f "$CONFIG" ] || { echo "CONFIG=$CONFIG does not exist (run the container with 'setup' first)" >&2; exit 1; }
exec .venv/bin/python serve/server.py --engine strata --config "$CONFIG" --port "${PORT:-8080}" --host "${HOST:-0.0.0.0}"
