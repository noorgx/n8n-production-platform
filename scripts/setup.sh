#!/usr/bin/env bash
# Start the platform and load the Git-versioned workflows. Idempotent: re-running re-imports the same ids.
set -euo pipefail
cd "$(dirname "$0")/.."
export MSYS_NO_PATHCONV=1
docker compose up -d --build --wait --wait-timeout 300 postgres redis n8n-main
# The first import on a fresh database can race n8n's migrations: retry a few times.
for i in 1 2 3 4 5; do
  docker compose exec -T n8n-main n8n import:credentials --input=/credentials/credentials.local.json && break
  echo "credential import failed (attempt $i), retrying"; sleep 5
done
docker compose exec -T n8n-main n8n import:workflow --separate --input=/workflows
for f in workflows/*.json; do
  id=$(python -c "import json,sys;print(json.load(open(sys.argv[1]))['id'])" "$f")
  # every workflow is published, the error handler too: n8n 3.x refuses to call an inactive error workflow
  docker compose exec -T n8n-main n8n publish:workflow --id="$id"
done
docker compose up -d --wait --wait-timeout 300
docker compose restart n8n-main n8n-webhook             # pick up the published workflows' webhooks
curl -sf --retry 40 --retry-all-errors --retry-delay 2 -o /dev/null -H "Host: n8n.localhost" http://localhost/healthz && echo "n8n ready behind Traefik"
