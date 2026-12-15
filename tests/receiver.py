"""Stand-in for Slack and the alerting endpoint: stores every POST; GET /received?path=/slack lists them; DELETE clears."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

store: list[dict] = []


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body):
        b = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_POST(self):
        n = int(self.headers.get("content-length") or 0)
        raw = self.rfile.read(n).decode() if n else ""
        try:
            body = json.loads(raw) if raw else None
        except ValueError:
            body = raw
        store.append({"path": urlparse(self.path).path, "body": body})
        self._send(200, {"ok": True})

    def do_GET(self):
        q = parse_qs(urlparse(self.path).query)
        path = q.get("path", [None])[0]
        self._send(200, [s for s in store if path is None or s["path"] == path])

    def do_DELETE(self):
        store.clear()
        self._send(200, {"ok": True})


ThreadingHTTPServer(("0.0.0.0", 9100), H).serve_forever()
