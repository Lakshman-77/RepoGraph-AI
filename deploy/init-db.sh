#!/bin/sh
set -eu
psql --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" -v ON_ERROR_STOP=1 <<'SQL'
\getenv password APP_PASSWORD
CREATE EXTENSION IF NOT EXISTS vector;
CREATE ROLE repograph LOGIN PASSWORD :'password';
GRANT CONNECT ON DATABASE repograph TO repograph;
GRANT USAGE, CREATE ON SCHEMA public TO repograph;
SQL
