# 3. Custom nodes as one community package with no runtime dependencies

Date: 2026-12-15. Status: accepted.

## Decision
- `n8n-nodes-ops-toolkit` (TypeScript, `n8n-workflow` 3.5.3 as peer): PII Redact, Dedupe (Redis), Verify Webhook Signature.
- Logic in plain modules (`lib/`) with unit tests; nodes are thin wrappers. Dedupe talks to Redis through a 100-line
  RESP client, so the package has zero runtime dependencies (what n8n's verified-node rules ask for).
- Dedupe stores sha256 of the key, never the raw email; `SET NX EX` is atomic across workers.
- Baked into the n8n image at build time (`N8N_CUSTOM_EXTENSIONS`); CI runs the tests inside the image build.
- npm publishing needs the owner's npm account (todo); CI checks the package contents with `npm pack --dry-run`.
