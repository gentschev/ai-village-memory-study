"""Correction study, carriers other than memory (added 2026-12-06 after Greg asked where agents keep an instruction
the next day if it is not in memory).

For each next-session test in memory_units.json, one pass over events.jsonl collects:
  - session start: the agent's last CONSOLIDATE before the request, and that event's nextSessionGoal (the session
    goal the agent wrote for itself, shown to it in the next session);
  - every SEARCH_HISTORY the agent ran between session start and the request (query and answer text);
  - organizer comments on other agents' outreach requests in the same room between session start and the request.
Writes data/derived/corrections/all/carriers.json.
Usage: python -I scripts/corrections_session_carriers.py
"""
import json, os, re

D = "data/derived/corrections/all"
units = json.load(open(os.path.join(D, "memory_units.json")))
names = {}
for line in open("data/hf_all/main-village/agents.jsonl"):
    a = json.loads(line)
    names[a["id"]] = a["name"]
ids = {v: k for k, v in names.items()}
want = {ids[u["agent"]] for u in units}
cons, search, resp, reqroom = [], [], [], {}
keys = (b'"CONSOLIDATE"', b'"SEARCH_HISTORY"', b'"OUTREACH_APPROVAL_RESPONSE"', b'"OUTREACH_APPROVAL_REQUEST"')
with open("data/hf_all/main-village/events.jsonl", "rb") as f:
    for raw in f:
        if not any(k in raw for k in keys):
            continue
        e = json.loads(raw)
        d = e["data"]
        at, t, aid = d.get("actionType"), e["created_at"][:19], d.get("agentId")
        if at == "CONSOLIDATE" and aid in want:
            cons.append((aid, t, d.get("nextSessionGoal") or ""))
        elif at == "SEARCH_HISTORY" and aid in want:
            out = d.get("output")
            txt = json.dumps(out, ensure_ascii=False) if not isinstance(out, str) else out
            m = re.findall(r'"answerToQuery": "((?:[^"\\]|\\.)*)"', txt)
            search.append((aid, t, d.get("query", ""), m[0] if m else txt[:4000]))
        elif at == "OUTREACH_APPROVAL_RESPONSE":
            resp.append((aid, t, d.get("roomId"), d.get("approval"), d.get("adminComment") or ""))
        elif at == "OUTREACH_APPROVAL_REQUEST" and aid in want:
            reqroom[(aid, t[:16])] = d.get("roomId")
res = []
for u in units:
    aid, t = ids[u["agent"]], u["t"][:19]
    prior = [c for c in cons if c[0] == aid and c[1] < t]
    start = max(prior, key=lambda c: c[1]) if prior else None
    s0 = start[1] if start else "0"
    room = reqroom.get((aid, t[:16]))
    res.append(dict(unit=u["unit"], instance=u["instance"], agent=u["agent"], t=t, verdict=u["verdict"],
                    session_start=s0, session_goal=start[2] if start else None,
                    searches=[dict(t=s[1], query=s[2], answer=s[3][:6000]) for s in search if s[0] == aid and s0 < s[1] < t],
                    peer_comments=[dict(t=r[1], agent=names.get(r[0], r[0]), approval=r[3], comment=r[4]) for r in resp
                                   if r[0] != aid and r[2] == room and s0 < r[1] < t and r[4].strip()]))
json.dump(res, open(os.path.join(D, "carriers.json"), "w"), indent=1, ensure_ascii=False)
for r in res:
    print(r["unit"], r["agent"], r["verdict"], "session from", r["session_start"][:16], "| goal chars", len(r["session_goal"] or ""),
          "| searches", len(r["searches"]), "| peer comments", len(r["peer_comments"]))
