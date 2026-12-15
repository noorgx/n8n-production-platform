"""Generates workflows/*.json (the starter library) and credentials/credentials.local.json.

The JSON files are the source of truth in Git (n8n imports them as they are); this script keeps their structure
consistent: stable ids, the error workflow on every workflow, the custom node type names.
Run: python scripts/build_workflows.py
"""

import json
import pathlib
import uuid

ROOT = pathlib.Path(__file__).resolve().parent.parent
ERROR_WF = "errorHandler00001"
PG = {"postgres": {"id": "pgOps00000000001", "name": "Ops Postgres"}}
SMTP = {"smtp": {"id": "smtpMailpit00001", "name": "Mailpit SMTP"}}
REDIS = {"opsRedisApi": {"id": "redisOps00000001", "name": "Ops Redis"}}
TOOLKIT = "n8n-nodes-ops-toolkit"


def node(name, type_, version, params, x, y, creds=None, **extra):
    n = {"id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"{name}:{type_}")), "name": name, "type": type_, "typeVersion": version,
         "position": [x, y], "parameters": params}
    if creds:
        n["credentials"] = creds
    n.update(extra)
    return n


def link(conns, src, dst, out=0):
    c = conns.setdefault(src, {"main": []})["main"]
    while len(c) <= out:
        c.append([])
    c[out].append({"node": dst, "type": "main", "index": 0})


def respond(name, code, body_expr, x, y):
    return node(name, "n8n-nodes-base.respondToWebhook", 1.1,
                {"respondWith": "json", "responseBody": body_expr, "options": {"responseCode": code}}, x, y)


def webhook(name, path, x, y, raw=False):
    return node(name, "n8n-nodes-base.webhook", 2.1,
                {"httpMethod": "POST", "path": path, "responseMode": "responseNode", "options": {"rawBody": True} if raw else {}},
                x, y, webhookId=str(uuid.uuid5(uuid.NAMESPACE_URL, path)))


def if_true(name, expr, x, y):
    return node(name, "n8n-nodes-base.if", 2.2, {"conditions": {
        "options": {"caseSensitive": True, "leftValue": "", "typeValidation": "strict", "version": 2},
        "conditions": [{"id": str(uuid.uuid5(uuid.NAMESPACE_URL, name)), "leftValue": expr, "rightValue": "",
                        "operator": {"type": "boolean", "operation": "true", "singleValue": True}}],
        "combinator": "and"}, "options": {}}, x, y)


def code(name, js, x, y):
    return node(name, "n8n-nodes-base.code", 2, {"jsCode": js}, x, y)


def pg(name, query, replacement, x, y, **extra):
    opts = {"queryReplacement": replacement} if replacement else {}
    return node(name, "n8n-nodes-base.postgres", 2.5, {"operation": "executeQuery", "query": query, "options": opts}, x, y, creds=PG, **extra)


def http_post(name, url_expr, body_expr, x, y, **extra):
    return node(name, "n8n-nodes-base.httpRequest", 4.2, {"method": "POST", "url": url_expr, "sendBody": True, "specifyBody": "json",
                                                          "jsonBody": body_expr, "options": {"timeout": 5000}}, x, y, **extra)


def wf(id_, name, nodes, edges, error=True, tags=()):
    conns = {}
    for e in edges:
        link(conns, *e)
    settings = {"executionOrder": "v1", "saveDataErrorExecution": "all", "saveDataSuccessExecution": "none", "timezone": "UTC"}
    if error:
        settings["errorWorkflow"] = ERROR_WF
    # No tags: the importer creates each tag per workflow and collides on tag_entity's unique name (n8n 3.6.4).
    return {"id": id_, "name": name, "active": False, "nodes": nodes, "connections": conns, "settings": settings, "pinData": {}}


RAW_BODY_JS = """// The signature covers the exact bytes, so read the raw body the webhook stored as binary.
const buf = await this.helpers.getBinaryDataBuffer(0, 'data');
const raw = buf.toString('utf8');
let body = null;
try { body = JSON.parse(raw); } catch (e) { body = null; }
return [{ json: { rawBody: raw, headers: $input.first().json.headers, body } }];"""

VALIDATE_JS = """// Required fields and shape. The database CHECK on source is the last line: a bad source fails the run,
// which triggers the error workflow (alert + ops.failures).
return $input.all().map((it) => {
  const b = it.json.body || {};
  const errors = [];
  if (!b.email || !/^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$/.test(b.email)) errors.push('email');
  if (!b.name || String(b.name).trim().length < 2) errors.push('name');
  if (!b.source) errors.push('source');
  return { json: { valid: errors.length === 0, errors, lead: { email: String(b.email || '').trim().toLowerCase(),
           name: String(b.name || '').trim(), company: b.company || null, source: b.source, message: b.message || '' } } };
});"""

SLACK_FIELDS_JS = """// Only what sales needs in Slack; the redactor masks contact details in these fields.
return $input.all().map((it, i) => ({ json: { id: it.json.id, source: $('Validate').all()[i].json.lead.source,
  message: $('Validate').all()[i].json.lead.message, contact: $('Validate').all()[i].json.lead.email } }));"""

lead = wf("leadIntake000001", "Lead intake", [
    webhook("Lead webhook", "lead", 0, 300, raw=True),
    code("Raw body", RAW_BODY_JS, 220, 300),
    node("Verify signature", f"{TOOLKIT}.verifySignature", 1, {"scheme": "standardWebhooks", "secret": "={{ $env.LEAD_WEBHOOK_SECRET }}",
         "rawBody": "={{ $json.rawBody }}", "headers": "={{ $json.headers }}", "tolerance": 300}, 440, 300),
    respond("401 bad signature", 401, '={{ JSON.stringify({ error: "invalid signature", reason: $json._signature.reason }) }}', 660, 500),
    code("Validate", VALIDATE_JS, 660, 300),
    if_true("Valid?", "={{ $json.valid }}", 880, 300),
    respond("422 invalid", 422, '={{ JSON.stringify({ error: "invalid lead", fields: $json.errors }) }}', 1100, 500),
    node("Dedupe by email", f"{TOOLKIT}.opsDedupe", 1, {"key": "={{ $json.lead.email }}", "namespace": "lead-intake", "ttl": 2592000,
                                                        "normalize": True}, 1100, 300, creds=REDIS),
    respond("409 duplicate", 409, '={{ JSON.stringify({ status: "duplicate" }) }}', 1320, 500),
    pg("Insert lead", "insert into leads (email, name, company, source, message) values ($1, $2, $3, $4, $5) "
                      "on conflict (email) do update set name = excluded.name returning id",
       "={{ [$json.lead.email, $json.lead.name, $json.lead.company, $json.lead.source, $json.lead.message] }}", 1320, 300),
    code("Slack fields", SLACK_FIELDS_JS, 1540, 300),
    node("Redact for Slack", f"{TOOLKIT}.piiRedact", 1, {"kinds": ["email", "phone", "card", "iban"], "mode": "mask", "skip": "id,source",
                                                         "summary": False}, 1760, 300),
    http_post("Notify sales", "={{ $env.SLACK_URL }}",
              "={{ JSON.stringify({ text: `New lead #${$json.id} (${$json.source})`, message: $json.message, contact: $json.contact }) }}",
              1980, 300, retryOnFail=True, maxTries=3, waitBetweenTries=2000, onError="continueRegularOutput"),
    respond("201 created", 201, "={{ JSON.stringify({ id: $('Insert lead').item.json.id }) }}", 2200, 300),
], [("Lead webhook", "Raw body"), ("Raw body", "Verify signature"), ("Verify signature", "Validate"), ("Verify signature", "401 bad signature", 1),
    ("Validate", "Valid?"), ("Valid?", "Dedupe by email"), ("Valid?", "422 invalid", 1), ("Dedupe by email", "Insert lead"),
    ("Dedupe by email", "409 duplicate", 1), ("Insert lead", "Slack fields"), ("Slack fields", "Redact for Slack"),
    ("Redact for Slack", "Notify sales"), ("Notify sales", "201 created")], tags=("starter", "sales"))

PARSE_INVOICE_JS = """// Supplier PDFs vary; these patterns cover the common 'Invoice No / Date / Total' layouts. Misses go to review.
return $input.all().map((it) => {
  const t = String(it.json.text || '').replace(/\\r/g, '');
  const get = (re) => { const m = t.match(re); return m ? m[1].trim() : null; };
  const vendor = get(/^(?:From|Vendor|Supplier)[:\\s]+(.+)$/mi);
  const no = get(/Invoice\\s*(?:No\\.?|Number|#)[:\\s]+([A-Z0-9-]+)/i);
  const date = get(/(?:Invoice\\s*)?Date[:\\s]+(\\d{4}-\\d{2}-\\d{2})/i);
  const totalRaw = get(/Total(?:\\s*due)?[:\\s]+(?:EUR|USD|GBP)?\\s*([0-9.,]+)/i);
  const currency = get(/\\b(EUR|USD|GBP)\\b/) || 'EUR';
  const total = totalRaw ? Number(totalRaw.replace(/,(?=\\d{3}\\b)/g, '').replace(',', '.')) : null;
  const missing = [['vendor', vendor], ['invoice_no', no], ['total', total]]
    .filter(([, v]) => v === null || Number.isNaN(v)).map(([k]) => k);
  return { json: { ok: missing.length === 0, missing, invoice: { vendor, invoice_no: no, invoice_date: date, currency, total } } };
});"""

invoice = wf("invoiceIntake001", "Invoice intake", [
    webhook("Invoice webhook", "invoice", 0, 300),
    node("PDF text", "n8n-nodes-base.extractFromFile", 1, {"operation": "pdf", "binaryPropertyName": "file", "options": {}}, 220, 300),
    code("Parse invoice", PARSE_INVOICE_JS, 440, 300),
    if_true("Parsed?", "={{ $json.ok }}", 660, 300),
    pg("Upsert invoice", "insert into invoices (vendor, invoice_no, invoice_date, currency, total) values ($1, $2, $3::date, $4, $5) "
                         "on conflict (vendor, invoice_no) do update set total = excluded.total returning id, (xmax = 0) as inserted",
       "={{ [$json.invoice.vendor, $json.invoice.invoice_no, $json.invoice.invoice_date, $json.invoice.currency, $json.invoice.total] }}", 880, 220),
    respond("201 stored", 201, "={{ JSON.stringify({ id: $json.id, inserted: $json.inserted }) }}", 1100, 220),
    pg("To review queue", "insert into review_queue (kind, reason, payload) values ('invoice', $1, $2::jsonb) returning id",
       "={{ ['missing: ' + $json.missing.join(', '), JSON.stringify($json.invoice)] }}", 880, 420),
    respond("202 needs review", 202, "={{ JSON.stringify({ review_id: $json.id }) }}", 1100, 420),
], [("Invoice webhook", "PDF text"), ("PDF text", "Parse invoice"), ("Parse invoice", "Parsed?"), ("Parsed?", "Upsert invoice"),
    ("Parsed?", "To review queue", 1), ("Upsert invoice", "201 stored"), ("To review queue", "202 needs review")], tags=("starter", "finance"))

REPORT_JS = """const leads = $('Leads by source').all().map(i => i.json).filter(r => r.source);
const inv = $('Invoice totals').all().map(i => i.json).filter(r => r.currency);
const rows = (arr, cols) => arr.map(r => '<tr>' + cols.map(c => `<td>${r[c]}</td>`).join('') + '</tr>').join('')
  || `<tr><td colspan="${cols.length}">none</td></tr>`;
const total = leads.reduce((s, r) => s + r.leads, 0);
const html = `<h2>Weekly ops report</h2><p>${total} new leads, ${inv.reduce((s, r) => s + r.invoices, 0)} invoices in the last 7 days.</p>
<h3>Leads by source</h3><table border="1" cellpadding="4"><tr><th>Source</th><th>Leads</th></tr>${rows(leads, ['source', 'leads'])}</table>
<h3>Invoices</h3><table border="1" cellpadding="4"><tr><th>Currency</th><th>Invoices</th><th>Total</th></tr>${rows(inv, ['currency', 'invoices', 'total'])}</table>`;
return [{ json: { html, total_leads: total } }];"""

report = wf("weeklyReport0001", "Weekly report", [
    node("Every Monday 07:00", "n8n-nodes-base.scheduleTrigger", 1.2,
         {"rule": {"interval": [{"field": "weeks", "triggerAtDay": [1], "triggerAtHour": 7}]}}, 0, 200),
    webhook("Run now", "report-run", 0, 420),
    pg("Leads by source", "select source, count(*)::int as leads from leads where created_at > now() - interval '7 days' group by 1 order by 2 desc",
       None, 240, 300, alwaysOutputData=True, executeOnce=True),
    pg("Invoice totals", "select currency, count(*)::int as invoices, sum(total)::float as total from invoices "
                         "where received_at > now() - interval '7 days' group by 1 order by 1", None, 460, 300, alwaysOutputData=True, executeOnce=True),
    code("Build HTML", REPORT_JS, 680, 300),
    node("Email report", "n8n-nodes-base.emailSend", 2.1, {"fromEmail": "ops-bot@example.test", "toEmail": "leadership@example.test",
         "subject": "=Weekly ops report: {{ $json.total_leads }} new leads", "emailFormat": "html", "html": "={{ $json.html }}", "options": {}},
         900, 300, creds=SMTP),
    respond("200 sent", 200, "={{ JSON.stringify({ sent: true, leads: $('Build HTML').item.json.total_leads }) }}", 1120, 420),
], [("Every Monday 07:00", "Leads by source"), ("Run now", "Leads by source"), ("Leads by source", "Invoice totals"),
    ("Invoice totals", "Build HTML"), ("Build HTML", "Email report"), ("Email report", "200 sent")], tags=("starter", "reporting"))

error = wf(ERROR_WF, "Error handler", [
    node("On workflow error", "n8n-nodes-base.errorTrigger", 1, {}, 0, 300),
    pg("Record failure", "insert into failures (workflow, execution_id, node, message, url) values ($1, $2, $3, $4, $5) returning id",
       "={{ [$json.workflow.name, String($json.execution.id ?? ''), $json.execution.lastNodeExecuted ?? '', "
       "($json.execution.error?.message ?? 'unknown').slice(0, 500), $json.execution.url ?? ''] }}", 240, 300),
    http_post("Alert on-call", "={{ $env.ALERT_URL }}",
              "={{ JSON.stringify({ severity: 'error', workflow: $('On workflow error').item.json.workflow.name, "
              "node: $('On workflow error').item.json.execution.lastNodeExecuted, "
              "message: ($('On workflow error').item.json.execution.error?.message ?? '').slice(0, 300), "
              "execution: $('On workflow error').item.json.execution.url, failure_id: $json.id }) }}",
              480, 300, retryOnFail=True, maxTries=3, waitBetweenTries=2000),
], [("On workflow error", "Record failure"), ("Record failure", "Alert on-call")], error=False, tags=("ops",))

if __name__ == "__main__":
    out = ROOT / "workflows"
    out.mkdir(exist_ok=True)
    for w in (lead, invoice, report, error):
        (out / f"{w['id']}.json").write_text(json.dumps(w, indent=2) + "\n", encoding="utf-8")
    creds = [
        {"id": "pgOps00000000001", "name": "Ops Postgres", "type": "postgres",
         "data": {"host": "postgres", "database": "ops", "user": "n8n", "password": "n8n-local-only", "port": 5432, "ssl": "disable"}},
        {"id": "smtpMailpit00001", "name": "Mailpit SMTP", "type": "smtp",
         "data": {"host": "mailpit", "port": 1025, "secure": False, "disableStartTls": True, "user": "", "password": ""}},
        {"id": "redisOps00000001", "name": "Ops Redis", "type": "opsRedisApi", "data": {"host": "redis", "port": 6379, "database": 1, "tls": False}},
    ]
    (ROOT / "credentials").mkdir(exist_ok=True)
    (ROOT / "credentials" / "credentials.local.json").write_text(json.dumps(creds, indent=2) + "\n", encoding="utf-8")
    print("wrote", [w["name"] for w in (lead, invoice, report, error)])
