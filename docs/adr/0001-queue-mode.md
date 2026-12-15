# 1. n8n in queue mode: main, webhook processor, workers

Date: 2026-12-15. Status: accepted.

## Decision
- n8n 3.6.4 (`n8nio/n8n:3.6.4`), `EXECUTIONS_MODE=queue`, Redis (Bull) as the queue, Postgres 17 as the database.
- Three roles: `n8n-main` (editor, API, schedules, `N8N_DISABLE_PRODUCTION_MAIN_PROCESS=true`), `n8n-webhook` (production
  webhooks only), `n8n-worker` x2 (`--concurrency=10`). Manual executions are offloaded to workers too.
- Binary data in the database (`N8N_DEFAULT_BINARY_DATA_MODE=database`): any container can read a PDF or raw body.
- Successful executions are not stored (`EXECUTIONS_DATA_SAVE_ON_SUCCESS=none`); failures are kept 14 days.

## Consequences
- A worker can die mid-load without losing requests (tested: one of two stopped, 10 of 10 leads still answered 201).
- Scale by adding workers (`WORKERS=n`); the webhook processor scales the same way behind Traefik.
