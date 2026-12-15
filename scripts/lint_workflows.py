"""Rules every workflow in workflows/ must follow (CI fails otherwise):
- unique id and name; the file name is the id
- errorWorkflow set (except the error handler itself), saveDataErrorExecution 'all'
- no pinned data (test data must not ship), not marked active in Git (activation is a deploy step)
- no secrets in parameters (tokens, passwords, keys): use credentials or $env
- credentials referenced by id exist in credentials/; custom node types exist in the ops-toolkit package
- webhooks respond through a Respond to Webhook node, and every path ends in one
"""

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SECRET = re.compile(r"(sk_live_|xox[bp]-|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY|(?i:password|api[_-]?key|token)\"?\s*[:=]\s*\"[^\"{$=]{6,})")


def main() -> int:
    errors = []
    # The registered node names, read from each node's description in the TypeScript source.
    custom = {"n8n-nodes-ops-toolkit." + re.search(r"^\t\tname: '(\w+)'", f.read_text(encoding="utf-8"), re.M).group(1)
              for f in (ROOT / "nodes/nodes").glob("*/*.node.ts")}
    creds = {c["id"] for c in json.loads((ROOT / "credentials/credentials.local.json").read_text())}
    seen_ids, seen_names = set(), set()
    files = sorted((ROOT / "workflows").glob("*.json"))
    for f in files:
        w = json.loads(f.read_text(encoding="utf-8"))
        tag = f.name
        if w["id"] != f.stem:
            errors.append(f"{tag}: file name must be the workflow id ({w['id']})")
        if w["id"] in seen_ids or w["name"] in seen_names:
            errors.append(f"{tag}: duplicate id or name")
        seen_ids.add(w["id"]); seen_names.add(w["name"])
        s = w.get("settings", {})
        is_error_handler = any(n["type"] == "n8n-nodes-base.errorTrigger" for n in w["nodes"])
        if not is_error_handler and not s.get("errorWorkflow"):
            errors.append(f"{tag}: settings.errorWorkflow missing")
        if s.get("saveDataErrorExecution") != "all":
            errors.append(f"{tag}: failed executions must be saved")
        if w.get("pinData"):
            errors.append(f"{tag}: pinned data must not be committed")
        if w.get("active"):
            errors.append(f"{tag}: active must be false in Git (publish on deploy)")
        names = {n["name"] for n in w["nodes"]}
        for n in w["nodes"]:
            raw = json.dumps(n["parameters"])
            if SECRET.search(raw):
                errors.append(f"{tag}: node '{n['name']}' looks like it contains a secret")
            for c in (n.get("credentials") or {}).values():
                if c["id"] not in creds:
                    errors.append(f"{tag}: node '{n['name']}' uses unknown credential {c['id']}")
            if n["type"].startswith("n8n-nodes-ops-toolkit.") and n["type"] not in custom:
                errors.append(f"{tag}: unknown custom node type {n['type']}")
        for src, outs in w["connections"].items():
            if src not in names:
                errors.append(f"{tag}: connection from missing node {src}")
            for branch in outs["main"]:
                for e in branch:
                    if e["node"] not in names:
                        errors.append(f"{tag}: connection to missing node {e['node']}")
        hooks = [n for n in w["nodes"] if n["type"] == "n8n-nodes-base.webhook"]
        for h in hooks:
            if h["parameters"].get("responseMode") != "responseNode":
                errors.append(f"{tag}: webhook '{h['name']}' must answer through a Respond to Webhook node")
            # every leaf reachable from the webhook is a Respond node (no path that leaves the caller hanging)
            stack, seen = [h["name"]], set()
            while stack:
                cur = stack.pop()
                if cur in seen:
                    continue
                seen.add(cur)
                nxt = [e["node"] for b in w["connections"].get(cur, {}).get("main", []) for e in b]
                if not nxt:
                    t = next(n["type"] for n in w["nodes"] if n["name"] == cur)
                    if t != "n8n-nodes-base.respondToWebhook":
                        errors.append(f"{tag}: path from '{h['name']}' ends at '{cur}' without responding")
                stack += nxt
    print(f"{len(files)} workflows checked")
    for e in errors:
        print("ERROR", e)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
