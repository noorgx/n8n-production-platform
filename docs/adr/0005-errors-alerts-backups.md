# 5. One error workflow, Prometheus alerts, nightly backups with a tested restore

Date: 2026-12-15. Status: accepted.

## Decision
- Every workflow sets `errorWorkflow` to "Error handler": it writes `ops.failures` (workflow, node, message, execution
  link) and posts to the on-call URL with retries. It must be published: n8n 3.x logs "is not active and cannot be executed"
  for an unpublished error workflow (found in testing).
- Prometheus scrapes main, webhook, workers and Traefik. Alerts: queue backlog > 100 for 5 min, worker down,
  > 5 failed executions in 15 min, > 2% webhook 5xx. Grafana dashboard provisioned from Git.
- Backups: `pg_dump -Fc` of both databases nightly, 7 days kept. CI restores the dump into a fresh database and
  counts the workflows (4).
- Retries: HTTP nodes retry 3 times with 2 s waits; Slack notification failures do not fail a lead.
