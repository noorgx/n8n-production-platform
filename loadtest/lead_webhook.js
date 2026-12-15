// Signed lead webhooks through Traefik -> webhook processor -> Redis queue -> workers -> response.
// Open model: RATE requests/s for DURATION. Every request is a new lead (unique email), so each one writes to Postgres.
import http from "k6/http";
import crypto from "k6/crypto";
import encoding from "k6/encoding";
import { check } from "k6";

const SECRET = __ENV.LEAD_WEBHOOK_SECRET || "whsec_bG9jYWwtb25seS1sZWFkLXNlY3JldC0wMQ==";
const KEY = encoding.b64decode(SECRET.replace("whsec_", ""));
const BASE = __ENV.BASE || "http://localhost";

export const options = {
  scenarios: { leads: { executor: "constant-arrival-rate", rate: Number(__ENV.RATE || 20), timeUnit: "1s", duration: __ENV.DURATION || "60s",
                        preAllocatedVUs: 50, maxVUs: 400 } },
  thresholds: { http_req_failed: ["rate<0.01"], "http_req_duration{expected_response:true}": ["p(95)<2000"] },
};

export default function () {
  const body = JSON.stringify({ email: `k6-${__VU}-${__ITER}-${Date.now()}@load.test`, name: "Load Test", source: "ads", message: "k6" });
  const id = `msg_${__VU}_${__ITER}_${Date.now()}`;
  const ts = Math.floor(Date.now() / 1000).toString();
  const sig = crypto.hmac("sha256", KEY, `${id}.${ts}.${body}`, "base64");
  const r = http.post(`${BASE}/webhook/lead`, body, { headers: { Host: "n8n.localhost", "content-type": "application/json",
    "webhook-id": id, "webhook-timestamp": ts, "webhook-signature": `v1,${sig}` } });
  check(r, { "201": (x) => x.status === 201 });
}
