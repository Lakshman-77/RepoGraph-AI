#!/bin/sh
# Create local credentials only once. A running volume keeps its original credentials.
set -eu
cd "$(dirname "$0")/.."
if [ -e .env ] || [ -L .env ]; then
    echo "Keeping existing .env"
    exit 0
fi
umask 077
set -C
admin=$(openssl rand -hex 32)
app=$(openssl rand -hex 32)
printf 'POSTGRES_PASSWORD=%s\nAPP_PASSWORD=%s\nREPOGRAPH_PORT=8780\n' "$admin" "$app" > .env
echo "Created .env for the local Compose stack"
