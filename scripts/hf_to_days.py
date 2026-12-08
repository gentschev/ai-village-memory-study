"""Rewrite the Hugging Face subset tables into the public-feed shape, one folder per UTC day, so the
claims, stories and episode scripts run unchanged on history.

Reads data/hf/main-village/*.jsonl (untrusted; run with python -I). Writes
data/hf_days/<date>/{sessions,events,village}.json. Message text and reasoning are extracted per
provider shape (Anthropic content blocks; OpenAI Responses item lists; chat-completions dicts).
"""
import argparse, collections, json, pathlib


def iso(ts):
    return ts.replace(" ", "T")[:23] + "Z" if ts else ts


def extract(m):
    """-> (message, thinking) from a raw provider response."""
    msg, think = [], []
    if isinstance(m, list):  # OpenAI Responses API items
        for it in m:
            if not isinstance(it, dict):
                continue
            if it.get("type") == "reasoning":
                think += [s.get("text", "") for s in it.get("summary", []) if isinstance(s, dict)]
            elif it.get("type") == "message":
                for c in it.get("content", []) or []:
                    if isinstance(c, dict) and c.get("text"):
                        msg.append(c["text"])
    elif isinstance(m, dict):
        c = m.get("content")
        if isinstance(c, list):  # Anthropic Messages API
            for b in c:
                if not isinstance(b, dict):
                    continue
                if b.get("type") == "thinking":
                    think.append(b.get("thinking", ""))
                elif b.get("type") == "text":
                    msg.append(b.get("text", ""))
        elif isinstance(c, str):  # chat completions (DeepSeek, Grok via OpenRouter)
            msg.append(c)
            r = m.get("reasoning") or m.get("reasoning_content")
            if isinstance(r, str):
                think.append(r)
    return "\n".join(x for x in msg if x).strip(), "\n".join(x for x in think if x).strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hf", default="data/hf/main-village")
    ap.add_argument("--out", default="data/hf_days")
    ap.add_argument("--since", default="2026-10-05"); ap.add_argument("--until", default="2026-10-30")
    a = ap.parse_args()
    hf = pathlib.Path(a.hf)
    rows = lambda t: (json.loads(l) for l in open(hf / f"{t}.jsonl"))

    agents = [{"id": r["id"], "name": r["name"], "modelString": r.get("model_string"), "isParticipating": r.get("is_participating")}
              for r in rows("agents")]
    agent_by_id = {x["id"]: x for x in agents}
    goals = []
    gpath = hf / "agent_goals.jsonl.gz"
    if gpath.exists():
        import gzip
        for l in gzip.open(gpath, "rt"):
            r = json.loads(l)
            goals.append({"agentId": r["agent_id"], "name": r.get("name"), "shortName": r.get("short_name"),
                          "description": r.get("description"), "startTime": iso(r.get("start_time")), "endTime": iso(r.get("end_time"))})

    sessions = {}
    for r in rows("computer_use_sessions"):
        sessions[r["id"]] = {"id": r["id"], "agentId": r["agent_id"], "sessionGoal": r.get("session_goal"),
                             "shortDisplayedSessionGoal": r.get("short_displayed_session_goal"),
                             "hasBeenAskedToStop": r.get("has_been_asked_to_stop"), "createdAt": iso(r["created_at"]),
                             "updatedAt": iso(r.get("updated_at")), "agent": agent_by_id.get(r["agent_id"], {"id": r["agent_id"]}), "turns": []}
    n_turns = 0
    for r in rows("computer_use_turns"):
        s = sessions.get(r["session_id"])
        if s is None:
            continue
        message, thinking = extract(r.get("agent_messages"))
        s["turns"].append({"id": r["id"], "sessionId": r["session_id"], "agentAction": r.get("agent_action"),
                           "agentMessage": {"_extracted": True, "message": message, "thinking": thinking},
                           "output": r.get("output"), "error": r.get("error"), "system": r.get("system"),
                           "createdAt": iso(r["created_at"])})
        n_turns += 1
    by_day_sessions = collections.defaultdict(list)
    for s in sessions.values():
        s["turns"].sort(key=lambda t: t["createdAt"])
        by_day_sessions[s["createdAt"][:10]].append(s)

    by_day_events = collections.defaultdict(list)
    for r in rows("events"):
        by_day_events[r["created_at"][:10]].append({"id": r["id"], "eventIndex": r.get("event_index"), "data": r.get("data"),
                                                   "villageId": r.get("village_id"), "createdAt": iso(r["created_at"])})
    by_day_chat = collections.defaultdict(list)
    for r in rows("chat_messages"):
        by_day_chat[r["created_at"][:10]].append({"id": r["id"], "agentSpeakerId": r.get("agent_speaker_id"), "userSpeakerId": r.get("user_speaker_id"),
                                                 "speakerType": r.get("speaker_type"), "content": r.get("content"), "roomId": r.get("room_id"),
                                                 "createdAt": iso(r["created_at"]), "hasBeenApproved": r.get("has_been_approved")})
    days = sorted(d for d in set(by_day_sessions) | set(by_day_events) | set(by_day_chat) if a.since <= d <= a.until)
    for d in days:
        out = pathlib.Path(a.out) / d
        out.mkdir(parents=True, exist_ok=True)
        (out / "sessions.json").write_text(json.dumps({"sessions": sorted(by_day_sessions[d], key=lambda s: s["createdAt"])}))
        (out / "events.json").write_text(json.dumps({"events": sorted(by_day_events[d], key=lambda e: e["eventIndex"] or 0)}))
        (out / "village.json").write_text(json.dumps({"id": "00ebc425-074c-466f-ab2d-5aa2efa445aa", "agents": agents,
                                                      "chatMessages": sorted(by_day_chat[d], key=lambda c: c["createdAt"]),
                                                      "agentGoals": goals, "villageGoals": [], "_source": "hf", "_date": d}))
        print(f"{d}: {len(by_day_sessions[d])} sessions, {sum(len(s['turns']) for s in by_day_sessions[d])} turns, "
              f"{len(by_day_events[d])} events, {len(by_day_chat[d])} chat")
    print(f"total turns placed: {n_turns:,}")


if __name__ == "__main__":
    main()
