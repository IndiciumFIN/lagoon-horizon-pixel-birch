#!/bin/sh
set -eu
cd /workspace/runtime

pg_up() {
  python3 -c "import psycopg; psycopg.connect('host=127.0.0.1 port=$1 user=postgres dbname=postgres').close()" >/dev/null 2>&1
}

start_pg() {
  name="$1"
  port="$2"
  sql="$3"
  if pg_up "$port"; then
    return
  fi
  mkdir -p /workspace/runtime/var/pglite
  (cd /workspace/runtime/pg && exec node server.mjs "/workspace/runtime/var/pglite/${name}" "$port" "/workspace/runtime/database/p02/${sql}" >>"/tmp/pglite-${name}.log" 2>&1) &
}

start_svc() {
  name="$1"
  port="$2"
  module="$3"
  shift 3
  body=$(curl -sf --max-time 1 "http://127.0.0.1:${port}/health" || true)
  want_db=0
  for arg in "$@"; do
    case "$arg" in
      AGCKO_DATABASE_URL=*) want_db=1 ;;
    esac
  done
  if [ "$want_db" -eq 0 ]; then
    if [ -n "$body" ]; then
      return
    fi
  else
    case "$body" in
      *agcko_app*) return ;;
    esac
    if [ -n "$body" ]; then
      for p in /proc/[0-9]*; do
        cmd=$(tr "\0" " " 2>/dev/null < "$p/cmdline" || true)
        case "$cmd" in
          *"uvicorn ${module}"*) kill "$(basename "$p")" 2>/dev/null || true ;;
        esac
      done
      j=0
      while [ "$j" -lt 40 ]; do
        if ! curl -sf --max-time 0.3 "http://127.0.0.1:${port}/health" >/dev/null 2>&1; then
          break
        fi
        j=$((j + 1))
        sleep 0.25
      done
    fi
  fi
  PYTHONPATH=/workspace/runtime "$@" python3 -m uvicorn "$module" --host 127.0.0.1 --port "$port" >>"/tmp/cko-${name}.log" 2>&1 &
}

start_pg catalog 5541 catalog.sql
start_pg execution 5542 execution.sql
start_pg evidence 5543 evidence.sql
start_pg approvals 5544 approvals.sql
start_pg identity 5545 identity.sql
i=0
while [ "$i" -lt 80 ]; do
  if pg_up 5541 && pg_up 5542 && pg_up 5543 && pg_up 5544 && pg_up 5545; then
    break
  fi
  i=$((i + 1))
  sleep 0.25
done

start_svc identity 8091 services.identity_app:app \
  env AGCKO_DATABASE_URL=postgresql://postgres@127.0.0.1:5545/postgres \
  AGCKO_MIGRATION=/workspace/runtime/database/p02/identity.sql
start_svc catalog 8092 services.catalog_app:app \
  env AGCKO_DATABASE_URL=postgresql://postgres@127.0.0.1:5541/postgres \
  AGCKO_MIGRATION=/workspace/runtime/database/p02/catalog.sql
start_svc evidence 8095 services.evidence_app:app \
  env AGCKO_DATABASE_URL=postgresql://postgres@127.0.0.1:5543/postgres \
  AGCKO_MIGRATION=/workspace/runtime/database/p02/evidence.sql
start_svc approvals 8094 services.approvals_app:app \
  env AGCKO_DATABASE_URL=postgresql://postgres@127.0.0.1:5544/postgres \
  AGCKO_MIGRATION=/workspace/runtime/database/p02/approvals.sql
start_svc tools 8096 services.tools_app:app
start_svc execution 8093 services.execution_app:app \
  env AGCKO_EVIDENCE_URL=http://127.0.0.1:8095 \
  AGCKO_DATABASE_URL=postgresql://postgres@127.0.0.1:5542/postgres \
  AGCKO_MIGRATION=/workspace/runtime/database/p02/execution.sql

mesh_ok=0
if curl -sf --max-time 1 http://127.0.0.1:8090/v1/architecture | grep -q 'in-process'; then
  mesh_ok=0
elif curl -sf --max-time 1 http://127.0.0.1:8090/v1/architecture | grep -q 'http'; then
  mesh_ok=1
fi
if [ "$mesh_ok" -eq 0 ]; then
  for p in /proc/[0-9]*; do
    cmd=$(tr "\0" " " 2>/dev/null < "$p/cmdline" || true)
    case "$cmd" in
      *"uvicorn app.main:app"*) kill "$(basename "$p")" 2>/dev/null || true ;;
    esac
  done
  sleep 0.3
  PYTHONPATH=/workspace/runtime \
    AGCKO_IDENTITY_URL=http://127.0.0.1:8091 \
    AGCKO_CATALOG_URL=http://127.0.0.1:8092 \
    AGCKO_EXECUTION_URL=http://127.0.0.1:8093 \
    AGCKO_APPROVALS_URL=http://127.0.0.1:8094 \
    AGCKO_EVIDENCE_URL=http://127.0.0.1:8095 \
    AGCKO_TOOLS_URL=http://127.0.0.1:8096 \
    python3 -m uvicorn app.main:app --host 127.0.0.1 --port 8090 >>/tmp/cko-engine.log 2>&1 &
fi
if curl -sf -o /dev/null --max-time 1 http://127.0.0.1:8080/; then
  exit 0
fi
cd /workspace
npm run dev >/tmp/dev-server.log 2>&1 &
exit 0
