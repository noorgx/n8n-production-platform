# Production n8n Platform + Custom Nodes

Showcase project (not client work). Self-hosted n8n set up the way a team runs it in production: queue mode with a
webhook processor and workers, Traefik, Postgres, Redis, Prometheus and Grafana, an error workflow with alerts, nightly
backups with a tested restore, workflows versioned in Git and tested in CI, and a TypeScript community node package.

n8n 3.6.4 · Redis 8 · Postgres 17 · Traefik 3.8 · Prometheus · Grafana 13 · TypeScript (n8n-workflow 3.5) · k6

![Grafana during the load tests](docs/grafana.png)

## Results

| What | Number |
|---|---|
| Lead webhook latency (signed, stored, Slack note) | **p95 54 ms at 60 req/s**, 0 errors (k6, 2 workers) |
| Throughput ceiling, this laptop | 2 workers: 98 leads/s · 4 workers: 117/s · 4 workers + connection budget: **139/s, 0 errors** |
| Bottleneck found | 6 n8n instances x pool 20 = 120 Postgres connections > 100: "too many clients", 0.73% of requests failed. Fixed with pool 10 per instance and max_connections 200 |
| Worker failure | one of two workers stopped mid-run: 10 of 10 leads still answered 201 |
| End-to-end checks | 10: valid lead (Slack note has email and phone masked), duplicate 409, bad and stale signatures 401, invalid 422, DB rejection runs the error workflow (ops.failures + alert), invoices parsed and stored idempotently, unreadable PDF to review queue, weekly report email, worker failover, queue metrics, backup restored into a fresh database (4 workflows) |
| Custom nodes | 3 nodes, 11 unit tests incl. the Standard Webhooks spec vector; zero runtime dependencies |
| Workflow lint | 8 rules on every workflow in Git (error workflow set, no secrets, no pinned data, every webhook path responds...) |

## Screenshots
Local platform after the end-to-end tests (10 passed) and a 2-minute k6 run at 60 req/s (7,201 leads, 0 errors, p95 51 ms).

| | |
|---|---|
| ![Workflows](docs/screenshots/01-workflows.png) **4 Git-versioned workflows**, all published; 21,363 production executions incl. the load tests | ![Grafana](docs/screenshots/04-grafana-60rps.png) **Grafana during the run:** queue drained, 2 workers, 0 failed executions, every response 201 |
| ![Lead](docs/screenshots/02-lead-intake.png) **Lead intake:** custom nodes verify the signature, dedupe by email, redact before Slack; 401 / 422 / 409 branches | ![Invoice](docs/screenshots/03-invoice-intake.png) **Invoice intake:** PDF text, parse, store or send to review |
| ![Report](docs/screenshots/05-weekly-report-email.png) **Weekly report** email from the scheduled workflow | |

## Architecture

```
            Traefik (file provider, rate limit 300/s on /webhook/*)
             |                      |
        n8n-main               n8n-webhook  --enqueue-->  Redis (Bull)  -->  n8n-worker x N (concurrency 10)
   editor, API, schedules      prod webhooks                                   ops-toolkit nodes
             \______________________|_______________________________________________/
                                Postgres 17: n8n (executions, binary data) + ops (leads, invoices, failures)
   Prometheus (4 alert rules) -> Grafana   ·   backup: pg_dump -Fc nightly, 7 days
```

## Custom nodes (`nodes/`, package `n8n-nodes-ops-toolkit`)

| Node | What it does |
|---|---|
| PII Redact | Masks, hashes (salted SHA-256) or removes emails, phone numbers (E.164 length), card numbers (Luhn-checked) and IBANs (mod-97 checked) in any field, nested too |
| Dedupe (Redis) | Two outputs: new and duplicate. Atomic `SET NX EX` across executions and workers; stores sha256 of the key, never the raw value |
| Verify Webhook Signature | Standard Webhooks, Stripe and GitHub schemes, constant-time compare, replay tolerance; valid and invalid outputs |

## Starter workflows (`workflows/`)

| Workflow | Flow |
|---|---|
| Lead intake | signed webhook -> verify -> validate -> dedupe -> Postgres -> redact -> Slack -> 201 / 401 / 409 / 422 |
| Invoice intake | PDF upload -> text -> parse vendor, number, date, total -> idempotent upsert (201) or review queue (202) |
| Weekly report | Monday 07:00 or on demand -> leads and invoices of the week -> HTML email |
| Error handler | set on every workflow: ops.failures row + on-call alert with the execution link |

## Run it

```bash
bash scripts/setup.sh                     # build image, start, import credentials + workflows, publish
python tests/make_pdfs.py && pytest tests/test_platform.py
docker run --rm -e BASE=http://host.docker.internal -e RATE=60 -v "$PWD/loadtest:/s" grafana/k6:1.4.2 run /s/lead_webhook.js
```

Editor: http://n8n.localhost · Grafana: http://localhost:3000 (`GRAFANA_PORT` to change) · Mailpit: http://localhost:8025

## Production todo (needs the owner)

| Needs | For |
|---|---|
| Domain + DNS | Traefik ACME certificates (add a certresolver to the entrypoint) |
| npm account | `npm publish` of n8n-nodes-ops-toolkit (CI already checks the package contents) |
| Real Slack webhook / on-call URL, SMTP | `SLACK_URL`, `ALERT_URL`, SMTP credential |
| Off-site backup bucket | copy `/backups` to S3 or similar |

## Cost (estimate)

| Item | Monthly |
|---|---|
| VM 4 vCPU / 16 GB (Hetzner CCX23 ~ EUR 31, AWS m7i.xlarge ~ $140) | EUR 31 to $140 |
| Backups (object storage, ~5 GB) | ~$1 |
| n8n Community Edition | $0 (self-hosted, fair-code licence) |

## Docs

- Diagrams: [docs/diagrams/architecture.drawio](docs/diagrams/architecture.drawio), 9 pages (context, containers,
  deployment, data flow, sequence with failure paths, use cases, modules, ERD, state machines).
- ADRs: [docs/adr](docs/adr).
