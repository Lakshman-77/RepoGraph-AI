#!/bin/sh
# Start the private local stack, warm the sample and check the user-facing workflow.
set -eu
cd "$(dirname "$0")/.."
case "${1:-}" in
  --chat) export COMPOSE_PROFILES=chat REPOGRAPH_MODEL_DIR=chat ;;
  --coder) export COMPOSE_PROFILES=chat REPOGRAPH_MODEL_DIR=coder ;;
  "") ;;
  *) echo "Usage: sh scripts/start.sh [--chat|--coder]" >&2; exit 2 ;;
esac
docker compose version >/dev/null
docker info >/dev/null
python3 --version
sh scripts/configure.sh
if [ "${1:-}" = --chat ]; then
    python3 scripts/download-model.py
elif [ "${1:-}" = --coder ]; then
    python3 scripts/download-model.py --coder
    set -- --chat
fi
docker compose up --build --detach --wait --wait-timeout 240
address=$(docker compose port app 8000)
python3 scripts/smoke.py --base "http://$address" --demo "$@"
echo "Open RepoGraph AI at http://$address/#demo"
