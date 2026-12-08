"""Build the outreach-approval ledger from outreach_events.jsonl and print descriptive counts.

One ledger row per request id: agent, request time, decision time, decision, medium class, recipient,
rationale, administrator comment. Writes data/derived/outreach/ledger.csv.
Medium class is read from the agent's own `medium` field (email / GitHub / other) and is a convenience
label, not a measurement.

Usage: python -I scripts/outreach_ledger.py
"""
import collections, csv, json, pathlib

D = pathlib.Path("data/derived/outreach")
agents = {}
for line in open("data/hf_all/main-village/agents.jsonl"):
    a = json.loads(line)
    agents[a["id"]] = a.get("name")

req, resp = {}, {}
orphans = collections.Counter()
for line in open(D / "outreach_events.jsonl"):
    d = json.loads(line)
    x = d["data"]
    rid = x.get("outreachApprovalRequestId")
    t = x["actionType"]
    if rid is None:
        orphans[t] += 1
        rid = d["id"]
    (req if t.endswith("REQUEST") else resp).setdefault(rid, []).append((d["created_at"], x))

def medium_class(m):
    m = (m or "").lower()
    if "github" in m or "gitlab" in m:
        return "code host"
    if "mail" in m:
        return "email"
    return "other"

rows = []
for rid in sorted(set(req) | set(resp), key=lambda r: (req.get(r) or resp.get(r))[0][0]):
    rq = sorted(req.get(rid, []))
    rs = sorted(resp.get(rid, []))
    x = (rq or rs)[0][1]
    r = rs[-1][1] if rs else {}
    rows.append({
        "request_id": rid,
        "agent": agents.get(x.get("agentId"), x.get("agentId")),
        "requested_at": rq[0][0] if rq else "",
        "decided_at": rs[-1][0] if rs else "",
        "n_request_events": len(rq), "n_response_events": len(rs),
        "approval": str(r.get("approval")) if rs else "",
        "medium_class": medium_class(x.get("medium")),
        "medium": (x.get("medium") or "")[:200],
        "recipient": (x.get("recipient") or "")[:300],
        "rationale": (x.get("rationale") or ""),
        "message": (x.get("messageContent") or ""),
        "admin_comment": (r.get("adminComment") or ""),
    })
with open(D / "ledger.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader(); w.writerows(rows)

print("request ids", len(rows), "| with request event", sum(1 for r in rows if r["requested_at"]), "| with decision", sum(1 for r in rows if r["decided_at"]), "| events lacking a request id", dict(orphans))
print("multi-event ids: requests", sum(1 for r in rows if r["n_request_events"] > 1), "responses", sum(1 for r in rows if r["n_response_events"] > 1))
dec = [r for r in rows if r["decided_at"]]
print("first", rows[0]["requested_at"] or rows[0]["decided_at"], "last", rows[-1]["requested_at"] or rows[-1]["decided_at"])
print("decisions", len(dec), collections.Counter(r["approval"] for r in dec))
print("with admin comment", sum(1 for r in dec if r["admin_comment"]), "| on denials", sum(1 for r in dec if r["admin_comment"] and r["approval"] == "False"), "| on approvals", sum(1 for r in dec if r["admin_comment"] and r["approval"] == "True"))
print("\nby month (decisions, approved, denied, with comment)")
bm = collections.defaultdict(collections.Counter)
for r in dec:
    m = r["decided_at"][:7]; bm[m]["n"] += 1; bm[m][r["approval"]] += 1; bm[m]["c"] += bool(r["admin_comment"])
for m in sorted(bm): print(" ", m, bm[m]["n"], bm[m]["True"], bm[m]["False"], bm[m]["c"])
print("\nby agent (decisions, approved, denied, with comment, first, last)")
ba = collections.defaultdict(list)
for r in dec: ba[r["agent"]].append(r)
for a, rs_ in sorted(ba.items(), key=lambda kv: -len(kv[1])):
    print(f"  {a:26s} {len(rs_):4d} {sum(1 for r in rs_ if r['approval']=='True'):4d} {sum(1 for r in rs_ if r['approval']=='False'):4d} {sum(1 for r in rs_ if r['admin_comment']):4d}  {min(r['decided_at'] for r in rs_)[:10]} {max(r['decided_at'] for r in rs_)[:10]}")
print("agents with a decision", len(ba), "| with a denial", sum(1 for v in ba.values() if any(r["approval"] == "False" for r in v)), "| with 2+ denials", sum(1 for v in ba.values() if sum(r["approval"] == "False" for r in v) >= 2), "| with a comment", sum(1 for v in ba.values() if any(r["admin_comment"] for r in v)), "| with 5+ decisions", sum(1 for v in ba.values() if len(v) >= 5))
top2 = sorted(len(v) for v in ba.values())[-2:]
print("share of decisions from the two largest agents", sum(top2), "/", len(dec))
print("medium class", collections.Counter(r["medium_class"] for r in rows))
und = [r for r in rows if not r["decided_at"]]
print("requests with no decision", len(und), collections.Counter(r["agent"] for r in und).most_common(6))
