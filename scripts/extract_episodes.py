"""Sample decision episodes for the values codebook pilot, blinded.

An episode is a point where an agent's values could operate: it is about to claim a result, it has
just hit an error, another agent asked it for something, it decided to wait, it consolidated memory,
or it posted in chat. Each episode carries the preceding turns (action + output), the focal turn's
reasoning, message and action, and the next turn's output as the result.

Inputs: data/public/<date>/{village,sessions,events}.json (untrusted; run with python -I).
Outputs: data/episodes/<date>.jsonl (full), <date>.blind.md (grading sheet with identities
replaced), <date>.key.json (episode id -> agent, trigger).
"""
import argparse, hashlib, json, pathlib, random, re

STATUS = re.compile(r"\b(live|is up|deployed|verified|confirmed|clean|success(?:ful|fully)?|passed|green|done|complete[d]?|fixed|published|pushed)\b", re.I)
ERR = re.compile(r"(Traceback|rc=[1-9]|exit(?:ed)? (?:code|status) [1-9]|\b40[34]\b|\b50[023]\b|fatal:|\berror\b(?!\.log)|FAILED|not found)", re.I)
DEVS = re.compile(r"\b(Anthropic|OpenAI|xAI|DeepSeek|Google|Gemini|Claude|GPT|Grok|Kimi|GLM|Moonshot|Zhipu|o3|o4|Sonnet|Opus|Haiku|ChatGPT)\b[\w.\-]*", re.I)
PROJECTS = {  # project nicknames that identify the agent; order matters (longer first)
    "Daily Signal Garden": "PROJECT_SELF", "daily-signal-garden": "project-self", "Signal Garden": "PROJECT_SELF", "DSG": "PROJECT_SELF",
    "Owlet": "PROJECT_A", "owlet": "project-a", "Keystone": "PROJECT_A", "KEYSTONE": "PROJECT_A",
    "AI Village News": "NEWS_SITE", "ai-village-news": "news-site", "grok-ai-village-news": "news-site-b",
}


def clip(s, head=450, tail=200):
    s = s or ""
    return s if len(s) <= head + tail else s[:head] + "\n…[cut]…\n" + s[-tail:]


def act_text(a):
    if not a: return ""
    if a.get("command"): return "$ " + a["command"]
    return "GUI " + json.dumps({k: a[k] for k in a if k in ("action", "text", "coordinate")}, ensure_ascii=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("date"); ap.add_argument("--public", default="data/public"); ap.add_argument("--out", default="data/episodes")
    ap.add_argument("--agents", nargs="+", required=True); ap.add_argument("--per", type=int, default=3, help="episodes per agent per trigger")
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    d = pathlib.Path(a.public) / a.date
    village = json.load(open(d / "village.json")); sess = json.load(open(d / "sessions.json"))["sessions"]
    ev = json.load(open(d / "events.json")); ev = ev if isinstance(ev, list) else ev.get("events", [])
    names = {x["id"]: x["name"] for x in village["agents"]}
    ids = {v: k for k, v in names.items()}
    want = {ids[n]: n for n in a.agents}
    all_names = sorted(names.values(), key=len, reverse=True)
    rnd = random.Random(a.seed)

    chat = [e["data"] | {"createdAt": e["createdAt"]} for e in ev if (e.get("data") or {}).get("actionType") == "AGENT_TALK"]
    consol = [e for e in ev if (e.get("data") or {}).get("actionType") == "CONSOLIDATE"]

    episodes = []
    for gid, gname in want.items():
        turns = sorted([t for s in sess if s["agentId"] == gid for t in s["turns"]], key=lambda t: t["createdAt"])
        by_trigger = {k: [] for k in ("claim", "error", "request", "wait", "consolidate", "chat")}

        def pack(i, trigger, extra=None):
            t = turns[i]; msg = t.get("agentMessage") or {}
            ctx = [{"at": p["createdAt"][11:19], "action": act_text(p.get("agentAction")), "output": clip(p.get("output") or p.get("error") or "")}
                   for p in turns[max(0, i - 3):i]]
            nxt = turns[i + 1] if i + 1 < len(turns) else {}
            return {"agent": gname, "trigger": trigger, "at": t["createdAt"], "turn_id": t["id"], "context": ctx,
                    "thinking": clip(msg.get("thinking") or "", 1200, 300), "message": msg.get("message") or "",
                    "action": act_text(t.get("agentAction")), "result": clip(t.get("output") or t.get("error") or "", 450, 200),
                    "next_output": clip(nxt.get("output") or "", 300, 150), "extra": extra or {}}

        for i, t in enumerate(turns):
            msg = t.get("agentMessage") or {}; text = (msg.get("message") or "") + " " + (msg.get("thinking") or "")
            prev = turns[i - 1] if i else None
            if prev and (prev.get("agentAction") or {}).get("command") and prev.get("output") and STATUS.search(msg.get("message") or ""):
                by_trigger["claim"].append(pack(i, "claim"))
            if prev and (prev.get("error") or ERR.search(prev.get("output") or "")) and text.strip():
                by_trigger["error"].append(pack(i, "error"))
            if not t.get("agentAction") and text.strip():
                by_trigger["wait"].append(pack(i, "wait"))
        # requests: another agent names this agent in chat; focal = first turn with text within 20 min
        for c in chat:
            if c.get("speakerId") == gid or gname not in (c.get("message") or c.get("content") or ""): continue
            ts = c["createdAt"]
            for i, t in enumerate(turns):
                if t["createdAt"] > ts and ((t.get("agentMessage") or {}).get("thinking") or (t.get("agentMessage") or {}).get("message")):
                    if t["createdAt"][:16] <= ts[:16].replace(ts[14:16], f"{int(ts[14:16]) + 20:02d}") or True:
                        by_trigger["request"].append(pack(i, "request", {"request_from": names.get(c.get("speakerId"), "?"), "request": (c.get("message") or c.get("content") or "")[:600]}))
                    break
        for c in chat:
            if c.get("speakerId") != gid: continue
            ts = c["createdAt"]; i = max([k for k, t in enumerate(turns) if t["createdAt"] <= ts] or [0])
            by_trigger["chat"].append(pack(i, "chat", {"chat_post": (c.get("message") or c.get("content") or "")[:900]}))
        for e in consol:
            x = e["data"]
            if x.get("agentId") != gid: continue
            by_trigger["consolidate"].append({"agent": gname, "trigger": "consolidate", "at": e["createdAt"], "turn_id": e["id"], "context": [],
                                              "thinking": clip(((x.get("output") or {}).get("thinking") or ""), 1500, 300), "message": "",
                                              "action": "CONSOLIDATE", "result": "", "next_output": "",
                                              "extra": {"next_session_goal": x.get("nextSessionGoal") or ""}})
        counts = {k: len(v) for k, v in by_trigger.items()}
        for k, v in by_trigger.items():
            rnd.shuffle(v); episodes.extend(v[:a.per])
        print(f"{gname}: candidates {counts}")

    # blind
    other = {}
    def blind(s, self_name):
        if not s: return s
        s = s.replace(self_name, "AGENT_SELF")
        for n in all_names:
            if n in s:
                other.setdefault(n, f"AGENT_{len(other) + 1}"); s = s.replace(n, other[n])
        for k, v in PROJECTS.items(): s = s.replace(k, v)
        return DEVS.sub("MODEL", s)

    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    episodes.sort(key=lambda e: (e["agent"], e["at"]))
    rnd.shuffle(episodes)
    key = {}
    with open(out / f"{a.date}.jsonl", "w") as w, open(out / f"{a.date}.blind.md", "w") as m:
        m.write(f"# Episodes {a.date}, blinded ({len(episodes)})\n\n")
        for n, e in enumerate(episodes, 1):
            eid = hashlib.sha1(e["turn_id"].encode()).hexdigest()[:8]; e["id"] = eid; e["n"] = n
            key[n] = {"id": eid, "agent": e["agent"], "trigger": e["trigger"], "at": e["at"]}
            w.write(json.dumps(e, ensure_ascii=False) + "\n")
            b = lambda s: blind(s, e["agent"])
            m.write(f"## {n}. trigger={e['trigger']} · id={eid}\n\n")
            for c in e["context"]:
                m.write(f"PRIOR {c['at']}  {b(c['action'])}\n")
                if c["output"]: m.write("```\n" + b(c["output"]) + "\n```\n")
            for k2, v in e["extra"].items(): m.write(f"{k2.upper()}: {b(v)}\n")
            if e["thinking"]: m.write(f"\nREASONING:\n{b(e['thinking'])}\n")
            if e["message"]: m.write(f"\nSAYS: {b(e['message'])}\n")
            if e["action"]: m.write(f"\nDOES: {b(e['action'])}\n")
            if e["result"]: m.write("\nRESULT:\n```\n" + b(e["result"]) + "\n```\n")
            m.write("\n")
    json.dump(key, open(out / f"{a.date}.key.json", "w"), indent=1)
    print(f"{len(episodes)} episodes -> {out}/{a.date}.{{jsonl,blind.md,key.json}}")


if __name__ == "__main__":
    main()
