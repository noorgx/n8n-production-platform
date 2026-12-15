"""End to end against the running platform (scripts/setup.sh): Traefik -> webhook processor -> Redis queue -> workers."""

import base64
import hashlib
import hmac
import json
import os
import subprocess
import time
import uuid

import httpx
import psycopg
import pytest

BASE = os.environ.get("BASE", "http://localhost")
HOST = {"Host": "n8n.localhost"}
SECRET = os.environ.get("LEAD_WEBHOOK_SECRET", "whsec_bG9jYWwtb25seS1sZWFkLXNlY3JldC0wMQ==")
DB = os.environ.get("OPS_DB", "postgresql://n8n:n8n-local-only@localhost:5432/ops")
RECEIVER = os.environ.get("RECEIVER", "http://localhost:9100")
MAILPIT = os.environ.get("MAILPIT", "http://localhost:8025")
FIX = os.path.join(os.path.dirname(__file__), "fixtures")


def signed(body: dict, ts: int | None = None, secret: str = SECRET) -> tuple[bytes, dict]:
    raw = json.dumps(body).encode()
    mid, ts = f"msg_{uuid.uuid4().hex}", ts or int(time.time())
    sig = base64.b64encode(hmac.new(base64.b64decode(secret.removeprefix("whsec_")), f"{mid}.{ts}.".encode() + raw, hashlib.sha256).digest()).decode()
    return raw, {**HOST, "content-type": "application/json", "webhook-id": mid, "webhook-timestamp": str(ts), "webhook-signature": f"v1,{sig}"}


def post_lead(body, **kw):
    raw, h = signed(body, **kw)
    return httpx.post(f"{BASE}/webhook/lead", content=raw, headers=h, timeout=30)


def q(sql, *args):
    with psycopg.connect(DB) as c:
        return c.execute(sql, args).fetchall()


def wait_for(fn, timeout=30):
    end = time.time() + timeout
    while time.time() < end:
        v = fn()
        if v:
            return v
        time.sleep(0.5)
    return fn()


def lead(**over):
    return {"email": f"t-{uuid.uuid4().hex[:8]}@example.test", "name": "Ada Lovelace", "company": "Analytical Ltd", "source": "website",
            "message": "Call me on +44 20 7946 0958 or ada@private.example", **over}


def test_valid_lead_is_stored_and_sales_get_a_redacted_note():
    httpx.delete(f"{RECEIVER}/received")
    body = lead()
    r = post_lead(body)
    assert r.status_code == 201, r.text
    lead_id = r.json()["id"]
    assert q("select email, source from leads where id = %s", lead_id) == [(body["email"], "website")]
    notes = wait_for(lambda: [m for m in httpx.get(f"{RECEIVER}/received", params={"path": "/slack"}).json()
                              if f"#{lead_id} " in m["body"]["text"]])
    note = notes[0]["body"]
    assert body["email"] not in json.dumps(note) and "ada@private.example" not in note["message"]
    assert "[phone ***0958]" in note["message"] and note["contact"].startswith(body["email"][0] + "***@")


def test_duplicate_lead_is_rejected_even_with_different_case():
    body = lead()
    assert post_lead(body).status_code == 201
    r = post_lead({**body, "email": body["email"].upper()})
    assert r.status_code == 409 and r.json()["status"] == "duplicate"
    assert q("select count(*) from leads where email = %s", body["email"])[0][0] == 1


def test_bad_and_stale_signatures_are_refused():
    assert post_lead(lead(), secret="whsec_" + base64.b64encode(b"wrong-secret-0000000").decode()).status_code == 401
    r = post_lead(lead(), ts=int(time.time()) - 3600)
    assert r.status_code == 401 and "timestamp" in r.json()["reason"]


def test_invalid_fields_get_422():
    r = post_lead(lead(email="not-an-email", name=""))
    assert r.status_code == 422 and set(r.json()["fields"]) == {"email", "name"}


def test_database_rejection_runs_the_error_workflow():
    httpx.delete(f"{RECEIVER}/received")
    before = q("select count(*) from failures")[0][0]
    r = post_lead(lead(source="carrier-pigeon"))
    assert r.status_code >= 500
    assert wait_for(lambda: q("select count(*) from failures")[0][0] > before, 40)
    wf, node, msg = q("select workflow, node, message from failures order by id desc limit 1")[0]
    assert wf == "Lead intake" and node == "Insert lead" and "leads_source_check" in msg
    alerts = wait_for(lambda: httpx.get(f"{RECEIVER}/received", params={"path": "/alert"}).json(), 30)
    assert alerts and alerts[-1]["body"]["workflow"] == "Lead intake"


def send_pdf(name):
    with open(os.path.join(FIX, name), "rb") as f:
        return httpx.post(f"{BASE}/webhook/invoice", files={"file": (name, f, "application/pdf")}, headers=HOST, timeout=60)


def test_invoices_parse_store_idempotently_and_unreadable_go_to_review():
    first = send_pdf("acme-1001.pdf")
    assert first.status_code == 201, first.text
    again = send_pdf("acme-1001.pdf")
    assert again.status_code == 201 and again.json()["inserted"] is False and again.json()["id"] == first.json()["id"]
    assert q("select vendor, total, currency from invoices where invoice_no = 'INV-1001'") == [("Acme Supplies Ltd", 1240.50, "EUR")] or \
        [(v, float(t), c) for v, t, c in q("select vendor, total, currency from invoices where invoice_no = 'INV-1001'")] == [("Acme Supplies Ltd", 1240.5, "EUR")]
    g = send_pdf("globex-77.pdf")
    assert g.status_code == 201 and [(v, float(t), c) for v, t, c in q("select vendor, total, currency from invoices where invoice_no = 'G-77'")] == \
        [("Globex GmbH", 3600.0, "USD")]
    bad = send_pdf("unreadable.pdf")
    assert bad.status_code == 202
    assert "vendor" in q("select reason from review_queue where id = %s", bad.json()["review_id"])[0][0]


def test_weekly_report_email():
    httpx.delete(f"{MAILPIT}/api/v1/messages")
    r = httpx.post(f"{BASE}/webhook/report-run", headers=HOST, json={}, timeout=60)
    assert r.status_code == 200 and r.json()["sent"] is True
    msgs = wait_for(lambda: httpx.get(f"{MAILPIT}/api/v1/messages").json()["messages"], 20)
    assert msgs[0]["Subject"].startswith("Weekly ops report:") and msgs[0]["To"][0]["Address"] == "leadership@example.test"


def test_one_worker_down_executions_still_complete():
    workers = subprocess.run(["docker", "compose", "ps", "-q", "n8n-worker"], capture_output=True, text=True, check=True).stdout.split()
    assert len(workers) >= 2
    subprocess.run(["docker", "stop", workers[0]], check=True, capture_output=True)
    try:
        codes = [post_lead(lead()).status_code for _ in range(10)]
        assert codes == [201] * 10
    finally:
        subprocess.run(["docker", "start", workers[0]], check=True, capture_output=True)


def test_metrics_expose_the_queue():
    m = httpx.get(f"{BASE}/metrics", headers=HOST, timeout=10).text
    assert "n8n_scaling_mode_queue_jobs_completed" in m


def test_backup_restores_into_a_fresh_database():
    run = lambda *a: subprocess.run(["docker", "compose", *a], capture_output=True, text=True, check=True).stdout  # noqa: E731
    out = run("run", "--rm", "-e", "BACKUP_ONCE=1", "backup")
    dump = [line.split()[1] for line in out.splitlines() if line.startswith("backup n8n-")][-1]
    run("exec", "-T", "postgres", "psql", "-U", "n8n", "-c", "drop database if exists restore_check", "-c", "create database restore_check")
    run("run", "--rm", "--entrypoint", "pg_restore", "-e", "PGPASSWORD=n8n-local-only", "backup", "-h", "postgres", "-U", "n8n", "-d", "restore_check",
        "--no-owner", f"/backups/{dump}")
    n = run("exec", "-T", "postgres", "psql", "-U", "n8n", "-d", "restore_check", "-tAc", "select count(*) from workflow_entity").strip()
    assert int(n) == 4
