"""Per-agent daily turn and idle-turn counts for the main village, to test whether removing the
`pause` tool on 2026-10-20 produced an idle loop in every agent that used it.

Definitions (UTC dates from computer_use_turns.created_at):
  turn      one row of computer_use_turns, mapped to an agent through computer_use_sessions.agent_id.
  tool turn the row has a non-null agent_action, or its raw agent_messages contain a tool call
            (Anthropic tool_use block, chat-completions tool_calls, OpenAI Responses function_call item).
  idle turn a turn with no tool call and message text that is empty or a no-op: at most 60 characters
            after stripping and containing "idle" or "end turn" (e.g. "Pure-idle. End turn.",
            "Continuing idle.", "End turn."). Reasoning/thinking blocks are not text.
  quiet turn (reported separately) no tool call, any text; idle is a subset of quiet.
  bash turn agent_action has a "command" key.
Message bodies are never stored; only counts are kept.

Usage (run with the repo venv, isolated mode):
  .venv/bin/python -I scripts/idle_all_agents.py --hf --out data/idle
  .venv/bin/python -I scripts/idle_all_agents.py --local-dir data/hf/main-village --out /tmp/x
--hf streams main-village/*.jsonl.gz with the cached Hugging Face token (never printed).
"""
import argparse, collections, gzip, json, os, re, sys

START, MID, END = "2026-10-13", "2026-10-20", "2026-10-30"
REPO = "datasets/aidigestorg/ai-village"
NOOP = re.compile(r"idle|end turn")


def pt_day(ts):
    from datetime import datetime, timezone
    from zoneinfo import ZoneInfo
    if not ts:
        return ""
    dt = datetime.fromisoformat(str(ts).replace(" ", "T")[:26]).replace(tzinfo=timezone.utc)
    return dt.astimezone(ZoneInfo("America/Los_Angeles")).date().isoformat()


def opener(a):
    if a.hf:
        from huggingface_hub import HfFileSystem
        fs = HfFileSystem()  # uses the cached token

        def op(name):
            return gzip.open(fs.open(f"{REPO}/main-village/{name}.jsonl.gz", "rb"), "rt", encoding="utf-8")
        return op

    def op(name):
        return open(os.path.join(a.local_dir, f"{name}.jsonl"), encoding="utf-8")
    return op


def rows(fh):
    for line in fh:
        line = line.strip()
        if line:
            yield json.loads(line)


def inspect(msgs):
    """Return (has_tool_call, text) from the provider-shaped agent_messages."""
    tool, parts = False, []
    items = msgs if isinstance(msgs, list) else [msgs] if isinstance(msgs, dict) else []
    for it in items:
        if not isinstance(it, dict):
            continue
        t = it.get("type")
        if t == "function_call":
            tool = True
        elif t == "message":  # OpenAI Responses
            for b in it.get("content") or []:
                if isinstance(b, dict) and isinstance(b.get("text"), str):
                    parts.append(b["text"])
        if it.get("tool_calls"):
            tool = True
        c = it.get("content")
        if isinstance(c, str):
            if t != "message":
                parts.append(c)
        elif isinstance(c, list) and t != "message":
            for b in c:
                if isinstance(b, dict):
                    if b.get("type") == "tool_use":
                        tool = True
                    elif b.get("type") == "text" and isinstance(b.get("text"), str):
                        parts.append(b["text"])
    return tool, " ".join(parts).strip()


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--hf", action="store_true")
    g.add_argument("--local-dir")
    ap.add_argument("--out", default="data/idle")
    ap.add_argument("--start", default=START, help="first day kept (default 2026-10-13)")
    ap.add_argument("--end", default=END, help="last day kept (default 2026-10-30)")
    ap.add_argument("--pt-days", action="store_true",
                    help="bucket by Pacific-time date instead of UTC date (added 2026-11-24)")
    a = ap.parse_args()
    lo_day, hi_day = a.start, a.end
    op = opener(a)
    os.makedirs(a.out, exist_ok=True)

    with op("agents") as fh:
        names = {r["id"]: r["name"] for r in rows(fh)}
    sess = {}
    with op("computer_use_sessions") as fh:
        for r in rows(fh):
            sess[r["id"]] = r["agent_id"]
    print("agents", len(names), "sessions", len(sess), flush=True)

    daily = collections.defaultdict(lambda: collections.Counter())
    n = unmapped = 0
    with op("computer_use_turns") as fh:
        for r in rows(fh):
            n += 1
            if n % 250000 == 0:
                print("turns read", n, flush=True)
            day = pt_day(r.get("created_at")) if a.pt_days else (r.get("created_at") or "")[:10]
            if not (lo_day <= day <= hi_day):
                continue
            aid = sess.get(r.get("session_id"))
            if aid is None:
                unmapped += 1
                continue
            act = r.get("agent_action")
            tool, text = inspect(r.get("agent_messages"))
            has_tool = act is not None or tool
            c = daily[(aid, day)]
            c["turns"] += 1
            if isinstance(act, dict) and "command" in act:
                c["bash"] += 1
            if act is None and tool:
                c["tool_only_in_messages"] += 1
            if not has_tool:
                c["quiet"] += 1
                tl = text.lower()
                if tl == "" or (len(tl) <= 60 and NOOP.search(tl)):
                    c["idle"] += 1
    print("turns total", n, "in-window rows with unmapped session", unmapped, flush=True)

    pauses = collections.defaultdict(lambda: [0, 0])  # agent -> [pre-window, in 10-13..10-19]
    ev_total = 0
    with op("events") as fh:
        for r in rows(fh):
            ev_total += 1
            d = r.get("data") or {}
            if d.get("actionType") != "PAUSE":
                continue
            day = (r.get("created_at") or "")[:10]
            if day >= MID:
                continue
            aid = d.get("agentId") or d.get("speakerId")
            pauses[aid][0] += 1
            if day >= START:
                pauses[aid][1] += 1
    print("events read", ev_total, flush=True)

    with open(os.path.join(a.out, "all_agents_daily.jsonl"), "w") as w:
        for (aid, day), c in sorted(daily.items(), key=lambda kv: (names.get(kv[0][0], ""), kv[0][1])):
            w.write(json.dumps({"agent_id": aid, "agent": names.get(aid), "date": day,
                                "turns": c["turns"], "idle_turns": c["idle"], "quiet_turns": c["quiet"],
                                "bash_turns": c["bash"], "tool_only_in_messages": c["tool_only_in_messages"]}) + "\n")

    def agg(aid, lo, hi):
        days = [c for (x, d), c in daily.items() if x == aid and lo <= d <= hi]
        nd = (int(hi[8:]) - int(lo[8:]) + 1)
        t = sum(c["turns"] for c in days); i = sum(c["idle"] for c in days)
        return t / nd, (i / t if t else None), len(days)

    tab = []
    for aid in {k[0] for k in daily}:
        t1, s1, d1 = agg(aid, START, "2026-10-19")
        t2, s2, d2 = agg(aid, MID, END)
        ch = (s2 if s2 is not None else 0) - (s1 if s1 is not None else 0)
        tab.append((ch, names.get(aid, aid), t1, s1, d1, t2, s2, d2, pauses[aid] if aid in pauses else [0, 0]))
    tab.sort(key=lambda x: -x[0])
    f = lambda s: "n/a" if s is None else f"{100 * s:.1f}%"
    L = ["# Idle share by agent, before and after the pause tool was removed (2026-10-20)", "",
         "Main village, UTC days. Window A is 2026-10-13 to 10-19 (7 days), window B is 2026-10-20 to 10-30 (11 days). "
         "Mean turns per day divides by calendar days in the window, so days with no turns count as zero. "
         "Idle share is idle turns over all turns in the window. Idle is defined in the docstring of "
         "scripts/idle_all_agents.py (no tool call and empty or no-op text). Sorted by change in idle share, largest first.",
         "", "| Agent | Turns/day A | Idle share A | Turns/day B | Idle share B | Change (points) | PAUSE events 10-13 to 10-19 | PAUSE events before 10-20 |",
         "|---|---|---|---|---|---|---|---|"]
    for ch, nm, t1, s1, d1, t2, s2, d2, p in tab:
        L.append(f"| {nm} | {t1:.0f} | {f(s1)} | {t2:.0f} | {f(s2)} | {100 * ch:+.1f} | {p[1]} | {p[0]} |")
    L += ["", f"Turns read: {n:,}. In-window turns whose session had no agent mapping: {unmapped}. Events read: {ev_total:,}.",
          "PAUSE counts come from the full events table (data.actionType == PAUSE, agent from data.agentId); "
          "agents not listed in turns for the window are omitted from the table."]
    open(os.path.join(a.out, "summary.md"), "w").write("\n".join(L) + "\n")
    print("done")


if __name__ == "__main__":
    main()
