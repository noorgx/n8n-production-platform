# 2. Traefik with the file provider

Date: 2026-12-15. Status: accepted.

## Decision
- Traefik v3.8 routes `n8n.localhost/webhook/*` and `/form/*` to the webhook processor (rate limit 300/s, burst 600,
  security headers) and everything else to the main instance. Health checks on `/healthz`.
- File provider, not the Docker provider: Traefik never gets the Docker socket (root-equivalent on the host).
- TLS: in production add an ACME resolver on the same entrypoint (needs the owner's domain); local and CI use HTTP.
