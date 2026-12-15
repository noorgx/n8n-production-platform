"""Writes docs/diagrams/architecture.drawio (9 pages). Run: python scripts/generate_diagrams.py
Export: draw.io -x -f png -p <page, from 1> -o docs/diagrams/<n>.png docs/diagrams/architecture.drawio
"""

import pathlib
from xml.sax.saxutils import escape

OUT = pathlib.Path(__file__).resolve().parent.parent / "docs" / "diagrams" / "architecture.drawio"

# One color meaning on every page
OURS = "#1971C2"  # built in this repo
EXT = "#E8590C"  # outside systems and people's tools
DATA = "#2B8A3E"  # data stores, queues, caches
INFRA = "#495057"  # hosting, CI, network
RED = "#C92A2A"  # failure path
GREY = "#868E96"
FILL = {OURS: "#E7F5FF", EXT: "#FFF4E6", DATA: "#EBFBEE", INFRA: "#F1F3F5", RED: "#FFF5F5"}

# AWS architecture icon colors (official categories)
AWS_COMPUTE = "#ED7100"
AWS_DB = "#C925D1"
AWS_STORAGE = "#7AA116"
AWS_NET = "#8C4FFF"
AWS_SEC = "#DD344C"
AWS_MGMT = "#E7157B"
AWS_APP = "#E7157B"


class Page:
    def __init__(self, key, name, w=1500, h=900):
        self.key, self.name, self.w, self.h = key, name, w, h
        self.cells, self.n = [], 1

    def id(self):
        self.n += 1
        return f"{self.key}{self.n}"

    def add(self, style, value="", x=0, y=0, w=120, h=60, parent="1", edge=False, src=None, tgt=None, points=None):
        cid = self.id()
        a = f'id="{cid}" value="{escape(value, {chr(34): "&quot;"})}" style="{style}" parent="{parent}"'
        if edge:
            a += ' edge="1"' + (f' source="{src}"' if src else "") + (f' target="{tgt}"' if tgt else "")
            pts = ""
            if points:
                pts = '<Array as="points">' + "".join(f'<mxPoint x="{px}" y="{py}"/>' for px, py in points) + "</Array>"
            geo = f'<mxGeometry relative="1" as="geometry">{pts}</mxGeometry>'
        else:
            a += ' vertex="1"'
            geo = f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/>'
        self.cells.append(f"<mxCell {a}>{geo}</mxCell>")
        return cid

    def title(self, text, sub=""):
        self.add("text;html=1;fontSize=20;fontStyle=1;align=left;verticalAlign=middle;", text, 40, 16, 1000, 32)
        if sub:
            self.add("text;html=1;fontSize=12;fontColor=#495057;align=left;verticalAlign=middle;", sub, 40, 46, 1300, 22)

    def box(self, label, x, y, w, h, color, bold=False, size=12):
        return self.add(
            f"rounded=1;arcSize=8;html=1;whiteSpace=wrap;fillColor={FILL.get(color, '#FFFFFF')};strokeColor={color};"
            f"strokeWidth=1.5;fontSize={size};{'fontStyle=1;' if bold else ''}",
            label, x, y, w, h,
        )

    def db(self, label, x, y, w=120, h=74, color=DATA):
        return self.add(
            f"shape=cylinder3;boundedLbl=1;backgroundOutline=1;size=10;html=1;whiteSpace=wrap;fillColor={FILL[color]};"
            f"strokeColor={color};strokeWidth=1.5;fontSize=11;",
            label, x, y, w, h,
        )

    def queue(self, label, x, y, w=150, h=48):
        return self.add(
            f"shape=mxgraph.basic.layered_rect;dx=8;html=1;whiteSpace=wrap;fillColor={FILL[DATA]};strokeColor={DATA};"
            "strokeWidth=1.5;fontSize=11;",
            label, x, y, w, h,
        )

    def redis(self, label, x, y, size=54):
        # Official Redis logo shape from the draw.io "mscae" / "cisco" set is not stable; use the AWS ElastiCache icon.
        return self.aws("elasticache_for_redis", label, x, y, AWS_DB, size)

    def group(self, label, x, y, w, h, color, dashed=True):
        return self.add(
            f"rounded=1;arcSize=3;html=1;fillColor=none;{'dashed=1;' if dashed else ''}strokeColor={color};strokeWidth=2;"
            f"verticalAlign=top;align=left;spacingLeft=10;spacingTop=4;fontStyle=1;fontColor={color};fontSize=12;",
            label, x, y, w, h,
        )

    def aws_group(self, kind, label, x, y, w, h, stroke, dashed=False):
        icons = {"cloud": "group_aws_cloud_alt", "region": "group_region", "vpc": "group_vpc2",
                 "public": "group_security_group", "private": "group_security_group", "az": None}
        icon = icons.get(kind)
        style = (
            f"points=[];outlineConnect=0;html=1;whiteSpace=wrap;fontSize=12;fontStyle=1;container=1;collapsible=0;"
            f"recursiveResize=0;shape=mxgraph.aws4.group;grIcon=mxgraph.aws4.{icon};strokeColor={stroke};fillColor=none;"
            f"verticalAlign=top;align=left;spacingLeft=30;fontColor={stroke};{'dashed=1;' if dashed else 'dashed=0;'}"
            if icon else
            f"rounded=0;html=1;fillColor=none;dashed=1;strokeColor={stroke};verticalAlign=top;align=center;fontColor={stroke};fontSize=12;fontStyle=1;"
        )
        return self.add(style, label, x, y, w, h)

    def aws(self, res, label, x, y, color, size=54):
        return self.add(
            f"sketch=0;outlineConnect=0;fontColor=#232F3E;gradientColor=none;fillColor={color};strokeColor=#ffffff;dashed=0;"
            f"verticalLabelPosition=bottom;verticalAlign=top;align=center;html=1;fontSize=11;fontStyle=0;aspect=fixed;"
            f"shape=mxgraph.aws4.resourceIcon;resIcon=mxgraph.aws4.{res};labelBackgroundColor=#FFFFFF;",
            label, x, y, size, size,
        )

    def person(self, label, x, y):
        return self.add(
            "shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;html=1;outlineConnect=0;fontSize=12;"
            "strokeColor=#343A40;fillColor=#FFFFFF;",
            label, x, y, 30, 56,
        )

    def arrow(self, s, t, label="", color=GREY, dashed=False, points=None, both=False):
        return self.add(
            f"edgeStyle=orthogonalEdgeStyle;rounded=1;html=1;endArrow=block;endFill=1;strokeColor={color};strokeWidth=1.5;"
            f"fontSize=10;labelBackgroundColor=#FFFFFF;{'dashed=1;' if dashed else ''}{'startArrow=block;startFill=1;' if both else ''}",
            label, edge=True, src=s, tgt=t, points=points,
        )

    def line(self, s, t, label=""):
        return self.add(f"endArrow=none;html=1;strokeColor={GREY};fontSize=10;labelBackgroundColor=#FFFFFF;", label, edge=True, src=s, tgt=t)

    def text(self, label, x, y, w=300, h=24, size=11, bold=False, color="#212529", align="left"):
        return self.add(
            f"text;html=1;whiteSpace=wrap;align={align};verticalAlign=middle;fontSize={size};fontColor={color};"
            f"{'fontStyle=1;' if bold else ''}",
            label, x, y, w, h,
        )

    def legend(self, x, y):
        self.text("Legend", x, y, 120, 20, 12, True)
        for i, (c, t) in enumerate([(OURS, "Built in this repo"), (EXT, "Outside system / user tool"),
                                    (DATA, "Data store / queue / cache"), (INFRA, "Hosting / CI / network"),
                                    (RED, "Failure path")]):
            self.add(f"rounded=1;html=1;fillColor={FILL[c]};strokeColor={c};strokeWidth=1.5;", "", x, y + 26 + i * 22, 16, 14)
            self.text(t, x + 24, y + 21 + i * 22, 190, 22, 11)

    def table(self, title, fields, x, y, color=DATA, w=240):
        h = 26 + 16 * len(fields)
        cid = self.add(
            f"swimlane;fontStyle=1;startSize=26;fillColor={FILL.get(color, '#fff')};strokeColor={color};html=1;fontSize=12;",
            title, x, y, w, h,
        )
        self.add("text;html=1;align=left;verticalAlign=top;spacingLeft=6;fontSize=10;whiteSpace=wrap;",
                 "<br>".join(fields), 0, 26, w, h - 26, parent=cid)
        return cid

    def az(self, path, label, x, y, size=50):
        return self.add(
            f"image;aspect=fixed;html=1;points=[];align=center;fontSize=11;image=img/lib/azure2/{path}.svg;"
            "verticalLabelPosition=bottom;verticalAlign=top;labelBackgroundColor=#FFFFFF;",
            label, x, y, size, size,
        )

    def phone(self, label, x, y, color=OURS):
        return self.add(
            f"shape=mxgraph.android.phone2;strokeWidth=2;html=1;fillColor={FILL[color]};strokeColor={color};"
            "verticalLabelPosition=bottom;verticalAlign=top;fontSize=11;whiteSpace=wrap;",
            label, x, y, 50, 90,
        )

    def state(self, label, x, y, color=OURS, w=150, h=50):
        return self.add(
            f"rounded=1;arcSize=30;html=1;whiteSpace=wrap;fillColor={FILL[color]};strokeColor={color};fontSize=11;",
            label, x, y, w, h,
        )

    def dot(self, x, y):
        return self.add("ellipse;html=1;fillColor=#212529;strokeColor=none;", "", x, y, 20, 20)

    def xml(self):
        edges = [c for c in self.cells if 'edge="1"' in c]
        others = [c for c in self.cells if 'edge="1"' not in c]
        body = '<mxCell id="0"/><mxCell id="1" parent="0"/>' + "".join(edges + others)
        return (
            f'<diagram id="{self.key}" name="{escape(self.name)}"><mxGraphModel dx="{self.w}" dy="{self.h}" grid="1" gridSize="10" '
            f'guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="{self.w}" '
            f'pageHeight="{self.h}" math="0" shadow="0"><root>{body}</root></mxGraphModel></diagram>'
        )


pages = []


def msg(p, xs, a, b, label, y, color="#212529"):
    p.add(f"endArrow=block;endFill=1;html=1;strokeColor={color};fontSize=10;labelBackgroundColor=#FFFFFF;fontColor={color};", label, edge=True)
    p.cells[-1] = p.cells[-1].replace('<mxGeometry relative="1" as="geometry"></mxGeometry>',
        f'<mxGeometry relative="1" as="geometry"><mxPoint x="{xs[a]}" y="{y}" as="sourcePoint"/><mxPoint x="{xs[b]}" y="{y}" as="targetPoint"/></mxGeometry>')


def lifelines(p, cols, top=90, gap=270, x0=60, height=780):
    xs = []
    for i, (n, c) in enumerate(cols):
        x = x0 + i * gap
        xs.append(x + 90)
        p.box(f"<b>{n}</b>", x, top, 180, 40, c)
        p.add(f"line;strokeWidth=1;direction=south;html=1;dashed=1;strokeColor={GREY};", "", x + 89, top + 40, 2, height)
    return xs


# ---------- 1. Context ----------
p = Page("ctx", "1 System context", 1400, 700)
p.title("System context (C4 level 1)", "Self-hosted n8n platform for an operations team")
ops = p.person("Ops / automation team", 60, 180)
dev = p.person("Workflow developer", 60, 430)
sysb = p.box("<b>n8n platform</b><br>queue mode, custom nodes,<br>Git-versioned workflows", 330, 290, 300, 100, OURS)
forms = p.box("<b>Website forms / partners</b><br>signed lead webhooks", 760, 100, 280, 60, EXT)
sup = p.box("<b>Suppliers</b><br>invoice PDFs", 760, 210, 280, 50, EXT)
slack = p.box("<b>Slack / on-call</b><br>lead notes, alerts", 760, 320, 280, 60, EXT)
mail = p.box("<b>Email (SMTP)</b><br>weekly report", 760, 430, 280, 50, EXT)
gh = p.box("<b>GitHub</b><br>workflows + nodes, CI, npm (todo)", 760, 540, 280, 60, INFRA)
p.arrow(forms, sysb, "POST /webhook/lead")
p.arrow(sup, sysb, "POST /webhook/invoice")
p.arrow(sysb, slack, "notes, alerts")
p.arrow(sysb, mail, "report")
p.arrow(ops, sysb, "editor, Grafana")
p.arrow(dev, gh, "PR", dashed=True, points=[(75, 600)])
p.arrow(gh, sysb, "import + publish", dashed=True)
p.legend(1110, 420)
pages.append(p)

# ---------- 2. Containers ----------
p = Page("cnt", "2 Containers", 1650, 860)
p.title("Containers (C4 level 2)", "docker compose; same shape on any container host")
tr = p.box("<b>Traefik v3.8</b> (file provider, no Docker socket)<br>/webhook/* rate limited -> webhook processor", 520, 100, 520, 60, INFRA)
main = p.box("<b>n8n-main</b><br>editor, API, schedules", 200, 260, 260, 70, OURS)
wh = p.box("<b>n8n-webhook</b><br>production webhooks only", 650, 260, 260, 70, OURS)
wk = p.box("<b>n8n-worker</b> x2 (to 4+)<br>--concurrency=10<br>ops-toolkit nodes", 1100, 250, 280, 90, OURS)
rd = p.redis("Redis 8<br>Bull queue,<br>dedupe keys", 760, 450, 64)
pg = p.db("Postgres 17<br>n8n (executions, binary data)<br>ops (leads, invoices, failures)", 340, 440, 280, 130)
pr = p.box("<b>Prometheus</b> + alert rules", 1100, 100, 240, 50, INFRA)
gf = p.box("<b>Grafana</b> (dashboard)", 1380, 100, 200, 50, INFRA)
bk = p.box("<b>backup</b><br>pg_dump nightly, 7 days", 340, 650, 280, 60, INFRA)
mp = p.box("Mailpit (SMTP)", 760, 650, 180, 50, INFRA)
rc = p.box("receiver (Slack / alert stand-in)", 980, 650, 260, 50, INFRA)
p.arrow(tr, main, "editor", points=[(330, 130)])
p.arrow(tr, wh, "webhooks")
p.arrow(wh, rd, "enqueue")
p.arrow(rd, wk, "jobs", points=[(1240, 482)])
p.arrow(main, pg, "")
p.arrow(wk, pg, "", points=[(1240, 380), (480, 380)])
p.arrow(wk, rd, "SET NX (dedupe)", dashed=True, points=[(1150, 400), (792, 400)])
p.arrow(pr, wk, "scrape", dashed=True)
p.arrow(gf, pr, "")
p.arrow(bk, pg, "")
p.arrow(wk, mp, "", dashed=True, points=[(1320, 620), (850, 620)])
p.arrow(wk, rc, "", dashed=True, points=[(1340, 640), (1110, 640)])
p.legend(60, 600)
pages.append(p)

# ---------- 3. Deployment ----------
p = Page("dep", "3 Deployment", 1600, 760)
p.title("Deployment: one container host (VM) per environment; CI builds the image and runs the full stack")
p.group("Host (e.g. 4 vCPU / 16 GB VM)", 40, 90, 900, 620, INFRA)
for i, (t, c) in enumerate([("traefik :80/:443 (ACME in production)", INFRA), ("n8n-main", OURS), ("n8n-webhook (scale: add replicas behind Traefik)", OURS),
                             ("n8n-worker x N (WORKERS=n)", OURS), ("postgres 17 (max_connections 200, pool 10 per instance)", DATA),
                             ("redis 8 (AOF, noeviction)", DATA), ("prometheus + grafana", INFRA), ("backup (pg_dump -Fc nightly)", INFRA)]):
    p.box(t, 70, 130 + i * 70, 840, 52, c)
p.group("GitHub Actions", 1000, 90, 560, 620, INFRA)
for i, t in enumerate(["nodes: tsc, 11 unit tests, npm pack --dry-run", "checks: workflow lint, generator drift, promtool, compose config",
                       "end-to-end: build image (tests run inside), setup.sh", "10 platform tests incl. worker failover + backup restore",
                       "k6: 20 req/s for 45 s, p95 < 2 s, errors < 1%"]):
    p.box(t, 1020, 130 + i * 100, 520, 70, INFRA)
pages.append(p)

# ---------- 4. Data flow ----------
p = Page("df", "4 Data flow", 1650, 640)
p.title("Data flow: a lead from the website to sales")
a = p.box("form POST<br>Standard Webhooks signature", 40, 150, 200, 70, EXT)
b = p.box("Traefik<br>rate limit", 290, 150, 150, 70, INFRA)
c = p.box("webhook processor<br>raw body (binary, DB)", 490, 150, 200, 70, OURS)
d = p.box("worker: Verify signature<br>(ops-toolkit)", 740, 150, 220, 70, OURS)
e = p.box("Validate -> Dedupe<br>(Redis SET NX, sha256 key)", 1010, 150, 240, 70, OURS)
f = p.db("ops.leads", 1300, 140, 140, 90)
g = p.box("PII Redact<br>-> Slack note", 1300, 300, 160, 60, OURS)
h = p.box("201 {id}", 1500, 160, 110, 50, OURS)
r1 = p.box("401 bad / stale signature", 740, 300, 220, 50, RED)
r2 = p.box("422 invalid / 409 duplicate", 1010, 300, 240, 50, RED)
r3 = p.box("DB rejects -> error workflow<br>ops.failures + alert", 1010, 430, 260, 60, RED)
for x, y, l in [(a, b, ""), (b, c, ""), (c, d, "queue"), (d, e, ""), (e, f, ""), (f, g, ""), (f, h, "")]:
    p.arrow(x, y, l)
p.arrow(d, r1, "", color=RED)
p.arrow(e, r2, "", color=RED)
p.arrow(f, r3, "CHECK fails", color=RED, points=[(1370, 460)])
p.legend(60, 430)
pages.append(p)

# ---------- 5. Sequence ----------
p = Page("seq", "5 Sequence", 1700, 960)
p.title("Sequence: signed lead in queue mode", "Normal path in black, failure paths in red")
xs = lifelines(p, [("Website", EXT), ("Traefik", INFRA), ("n8n-webhook", OURS), ("Redis", DATA), ("n8n-worker", OURS), ("Postgres", DATA)], height=800)
msg(p, xs, 0, 1, "POST /webhook/lead + webhook-signature", 160)
msg(p, xs, 1, 2, "route (rate limit ok)", 200)
msg(p, xs, 2, 5, "execution + raw body (binary in DB)", 240)
msg(p, xs, 2, 3, "enqueue job", 280)
msg(p, xs, 3, 4, "job", 320)
msg(p, xs, 4, 3, "SET n8n:dedupe:lead-intake:<sha256> NX EX 30d -> OK", 360)
msg(p, xs, 4, 5, "insert lead returning id", 400)
msg(p, xs, 4, 3, "job done (Respond to Webhook result)", 440)
msg(p, xs, 2, 0, "201 {id} (~45 ms p50 at 60 req/s)", 480)
p.add(f"rounded=1;arcSize=4;html=1;whiteSpace=wrap;fillColor=none;strokeColor={RED};strokeWidth=1.5;fontSize=12;align=left;verticalAlign=top;spacingLeft=12;spacingTop=6;",
      "<b>alt: failure paths</b>", 40, 520, 1640, 420)
msg(p, xs, 4, 2, "signature mismatch / timestamp > 300 s -> 401", 570, RED)
msg(p, xs, 3, 4, "SET NX -> nil: duplicate -> 409", 615, RED)
msg(p, xs, 5, 4, "CHECK violation -> execution error -> error workflow", 660, RED)
msg(p, xs, 4, 5, "error workflow: insert ops.failures, POST alert", 705, RED)
msg(p, xs, 3, 4, "worker stopped mid-load: other workers take the jobs (10/10 answered)", 755, RED)
msg(p, xs, 5, 2, "pool exhausted (6 x 20 > 100): 'too many clients' -> fixed: pool 10, max 200", 805, RED)
msg(p, xs, 1, 0, "over 300 req/s: 429 from Traefik", 850, RED)
pages.append(p)

# ---------- 6. Use cases ----------
p = Page("uc", "6 Use cases", 1400, 700)
p.title("Use cases")
op = p.person("Ops engineer", 80, 200)
dv = p.person("Workflow developer", 1250, 300)
p.group("n8n platform", 260, 90, 900, 570, OURS)
items = [("Watch queue, latency, failures (Grafana)", 290, 120), ("Get alerted on failed runs", 290, 200), ("Scale workers", 290, 280),
         ("Restore from a nightly backup", 290, 360), ("Receive leads and invoices automatically", 290, 440), ("Read the weekly report", 290, 520),
         ("Change a workflow in a PR, CI tests it", 740, 200), ("Build and test custom nodes", 740, 300), ("Deploy: import + publish", 740, 400)]
els = [p.add(f"ellipse;html=1;whiteSpace=wrap;fillColor={FILL[OURS]};strokeColor={OURS};fontSize=11;", t, x, y, 380, 56) for t, x, y in items]
for k in range(6):
    p.line(op, els[k])
for k in (6, 7, 8):
    p.line(dv, els[k])
pages.append(p)

# ---------- 7. Modules ----------
p = Page("mod", "7 Modules", 1500, 760)
p.title("Modules")
for k, (t, f) in enumerate([("nodes/lib/redact.ts", ["email, phone (E.164), card (Luhn), IBAN (mod-97)"]), ("nodes/lib/signature.ts", ["Standard Webhooks, Stripe, GitHub"]),
                            ("nodes/lib/resp.ts", ["RESP2 client: SET NX EX, AUTH, TLS"]), ("nodes/nodes/*", ["PiiRedact, Dedupe, VerifySignature"]),
                            ("nodes/test/*", ["11 vitest tests incl. spec vector"])]):
    p.table(t, f, 60, 110 + k * 110, OURS, 360)
for k, (t, f) in enumerate([("workflows/*.json", ["lead, invoice, weekly report, error handler"]), ("scripts/build_workflows.py", ["generator (CI checks drift)"]),
                            ("scripts/lint_workflows.py", ["8 rules"]), ("scripts/setup.sh", ["import, publish, restart"]),
                            ("tests/test_platform.py", ["10 end-to-end checks"])]):
    p.table(t, f, 490, 110 + k * 110, OURS if k < 4 else INFRA, 360)
for k, (t, f) in enumerate([("docker/traefik", ["routers, rate limit, headers"]), ("docker/prometheus", ["scrape + 4 alert rules"]),
                            ("docker/grafana", ["datasource + 8-panel dashboard"]), ("docker/backup", ["pg_dump loop"]), ("loadtest/lead_webhook.js", ["k6, signed requests"])]):
    p.table(t, f, 920, 110 + k * 110, INFRA, 360)
pages.append(p)

# ---------- 8. ERD ----------
p = Page("erd", "8 ERD", 1500, 700)
p.title("ops database (the workflows' data); n8n's own schema is managed by n8n")
p.table("leads", ["<b>id</b>", "email (unique)", "name, company", "source CHECK (website|event|referral|ads)", "message, created_at"], 60, 110, OURS, 320)
p.table("invoices", ["<b>id</b>", "vendor, invoice_no (unique pair)", "invoice_date, currency", "total CHECK >= 0, received_at"], 440, 110, OURS, 320)
p.table("review_queue", ["<b>id</b>", "kind, reason, payload jsonb"], 820, 110, OURS, 280)
p.table("failures", ["<b>id</b>", "workflow, execution_id, node", "message, url, created_at"], 820, 280, RED, 280)
p.table("Redis (db 1)", ["n8n:dedupe:<namespace>:<sha256(key)>", "value: first-seen ms, TTL 30 days"], 60, 360, DATA, 360)
p.table("n8n database", ["workflow_entity, credentials_entity (encrypted)", "execution_entity (failures kept 14 days)", "binary data (database mode)"], 440, 360, INFRA, 360)
pages.append(p)

# ---------- 9. States ----------
p = Page("st", "9 State machine", 1550, 640)
p.title("State machines: an execution in queue mode and a webhook request")
d1 = p.dot(40, 135)
s = [p.state(t, 100 + i * 230, 120, c, 190) for i, (t, c) in enumerate([("new (webhook)", EXT), ("waiting in queue", INFRA), ("running on a worker", OURS), ("success (not stored)", DATA)])]
p.arrow(d1, s[0], "")
for x, y in zip(s, s[1:], strict=False):
    p.arrow(x, y, "")
er = p.state("error: saved 14 days,<br>error workflow runs", 560, 270, RED, 230)
p.arrow(s[2], er, "node fails", color=RED)
p.arrow(s[2], s[1], "worker dies: job stalls, re-queued", dashed=True, points=[(655, 90), (425, 90)])
d2 = p.dot(40, 445)
r = [p.state(t, 100 + i * 250, 430, c, 200) for i, (t, c) in enumerate([("received", EXT), ("signature valid", OURS), ("validated", OURS), ("new key", DATA)])]
p.arrow(d2, r[0], "")
for x, y in zip(r, r[1:], strict=False):
    p.arrow(x, y, "")
ends = [("401", 1, RED), ("422", 2, RED), ("409", 3, RED)]
for t, i, c in ends:
    e2 = p.state(t, 140 + (i - 1) * 250, 540, c, 120, 40)
    p.arrow(r[i - 1], e2, "", color=RED)
done = p.state("201", 1150, 430, DATA, 120)
p.arrow(r[3], done, "")
p.legend(1250, 120)
pages.append(p)

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text('<mxfile host="generate_diagrams.py">' + "".join(pg.xml() for pg in pages) + "</mxfile>\n", encoding="utf-8")
print(f"wrote {OUT} ({len(pages)} pages)")
