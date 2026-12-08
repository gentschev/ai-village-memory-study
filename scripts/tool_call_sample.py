"""Sample of tool calls made while the pause tool was gone, for the agents whose turns moved to a two-minute
spacing and for three comparison agents (added 2026-12-05, asked for by both outside reviewers).
One pass over the dataset's computer_use_turns (ordered by time). For each target agent, 10-20 to 11-04 Pacific:
  - counts of tool names per day (the structural 'name' field; the scaffold's agent_action.action for computer
    actions); no text is matched;
  - a seeded random sample of 12 turns that call a tool with no computer action: time, tool name, the call's
    input (first 700 characters), and the seconds to the agent's next turn;
  - the agent's first 30 turns from 9:00 on 10-20 (time, tool name, input, first 300 characters).
The sample is for reading. Email addresses in saved inputs are replaced by "[email]" and typed text (the
computer tool's type action) is not stored. Output: <out_dir>/tool_call_sample.json and tool_call_sample.md.
Usage: python -I scripts/tool_call_sample.py data/derived/turns   (optional: <local raw dir> <agent,agent> for a test)"""
import collections, gzip, json, os, random, re, sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shapes  # noqa: E402

REPO = "datasets/aidigestorg/ai-village"
PT = ZoneInfo("America/Los_Angeles")
AGENTS = ["Claude Opus 4.6", "Claude Fable 5.1", "Muse Spark 1.3", "GPT-6 Astra", "GLM-5.3 Flash",
          "GPT-5.6 Sol", "Claude Sonnet 4.5", "GPT-5.4"]
START, END, K = "2026-10-20", "2026-11-04", 12
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")   # redaction of addresses in saved excerpts, not a measure


def calls(msgs):
    """(name, input) for each tool call in the output, by structure."""
    out = []
    items = msgs if isinstance(msgs, list) else [msgs] if isinstance(msgs, dict) else []
    exp = []
    for it in items:
        if isinstance(it, dict) and "candidates" in it:
            for c in it.get("candidates") or []:
                if isinstance(c, dict):
                    exp.append(c.get("content") if isinstance(c.get("content"), dict) else c)
        else:
            exp.append(it)
    for it in exp:
        if not isinstance(it, dict):
            continue
        if it.get("type") in shapes.TOOL_ITEM_TYPES:
            out.append((it.get("name") or it.get("type"), it.get("arguments") or it.get("input") or it.get("action")))
        for tc in it.get("tool_calls") or []:
            if isinstance(tc, dict):
                f = tc.get("function") or {}
                out.append((f.get("name") or tc.get("name"), f.get("arguments") or tc.get("arguments")))
        c = it.get("content")
        if isinstance(c, list):
            for b in c:
                if isinstance(b, dict) and b.get("type") in shapes.TOOL_BLOCK_TYPES:
                    out.append((b.get("name"), b.get("input")))
        for p in it.get("parts") or []:
            if isinstance(p, dict) and isinstance(p.get("functionCall"), dict):
                out.append((p["functionCall"].get("name"), p["functionCall"].get("args")))
    return [(n, i if isinstance(i, str) else json.dumps(i, ensure_ascii=False)) for n, i in out if n]


def main(out_dir, local=None, agents=None):
    global AGENTS
    if agents:                                   # test run on a local copy with other agents
        AGENTS = agents.split(",")
    if local:
        op = lambda name: open(os.path.join(local, f"{name}.jsonl"), encoding="utf-8")
    else:
        from huggingface_hub import HfFileSystem
        fs = HfFileSystem()
        op = lambda name: gzip.open(fs.open(f"{REPO}/main-village/{name}.jsonl.gz", "rb"), "rt", encoding="utf-8")
    names = {json.loads(l)["id"]: json.loads(l)["name"] for l in op("agents") if l.strip()}
    sess = {}
    for l in op("computer_use_sessions"):
        if l.strip():
            r = json.loads(l)
            if names.get(r["agent_id"]) in AGENTS:
                sess[r["id"]] = names[r["agent_id"]]
    print("sessions of target agents", len(sess), flush=True)
    rng = random.Random(20261205)
    by_day = collections.defaultdict(collections.Counter)
    seen = collections.Counter(); samp = collections.defaultdict(list); first = collections.defaultdict(list)
    times = collections.defaultdict(list)
    n = 0
    for l in op("computer_use_turns"):
        n += 1
        if n % 1000000 == 0:
            print("read", n, l[l.rfind('"created_at"'):][14:26], flush=True)
        i = l.rfind('"created_at"')
        day = l[i:i + 40].split('"')[3][:10] if i >= 0 else ""
        if day < "2026-10-20":
            continue
        if day > "2026-11-05":
            break
        r = json.loads(l)
        ag = sess.get(r.get("session_id"))
        if not ag:
            continue
        ts = str(r["created_at"])
        dt = datetime.fromisoformat(ts.replace(" ", "T")[:26]).replace(tzinfo=timezone.utc).astimezone(PT)
        d = dt.date().isoformat()
        if not (START <= d <= END):
            continue
        times[ag].append(dt.timestamp())
        act = r.get("agent_action")
        action = act.get("action") if isinstance(act, dict) else None
        cs = calls(r.get("agent_messages"))
        label = f"computer:{action}" if action else (cs[0][0] if cs else "(no tool call)")
        by_day[ag][(d, label)] += 1
        inp = cs[0][1] if cs else (json.dumps(act, ensure_ascii=False) if act else "")
        if action == "type":
            inp = "[typed text not stored]"          # may be an email to an outside person
        row = {"t": dt.strftime("%m-%d %H:%M:%S"), "ts": dt.timestamp(), "tool": label, "input": EMAIL.sub("[email]", inp)}
        if d == "2026-10-20" and dt.hour >= 9 and len(first[ag]) < 30:
            first[ag].append({**row, "input": row["input"][:300]})
        if cs and not action:
            seen[ag] += 1
            row["input"] = row["input"][:700]
            if len(samp[ag]) < K:
                samp[ag].append(row)
            else:
                j = rng.randrange(seen[ag])
                if j < K:
                    samp[ag][j] = row
    for ag in AGENTS:
        ts = sorted(times[ag])
        nxt = {a: b - a for a, b in zip(ts, ts[1:])}
        for row in samp[ag]:
            row["sec_to_next_turn"] = round(nxt.get(row["ts"], -1))
        samp[ag].sort(key=lambda r: r["ts"])
    out = {"agents": AGENTS, "window": [START, END],
           "tool_names_by_day": {ag: [[d, lab, c] for (d, lab), c in sorted(by_day[ag].items())] for ag in AGENTS},
           "eligible_turns": dict(seen), "sample": samp, "first_turns_10_20": first}
    json.dump(out, open(os.path.join(out_dir, "tool_call_sample.json"), "w"), indent=1, ensure_ascii=False)
    with open(os.path.join(out_dir, "tool_call_sample.md"), "w") as f:
        f.write(f"# Tool calls while the pause tool was gone ({START} to {END} Pacific)\n\n")
        f.write("Email addresses are replaced by [email] and typed text is not stored. \"next turn after\" is the "
                "seconds from this turn to the agent's next turn.\n\n")
        for ag in AGENTS:
            tot = collections.Counter()
            for (d, lab), c in by_day[ag].items():
                tot[lab] += c
            f.write(f"## {ag}\n\nTurns by tool name: " + "; ".join(f"{k} {v}" for k, v in tot.most_common(8)) + "\n\n")
            f.write(f"Random sample of {len(samp[ag])} of {seen[ag]} tool calls with no computer action:\n\n")
            for row in samp[ag]:
                f.write(f"- {row['t']} `{row['tool']}` next turn after {row['sec_to_next_turn']} s: "
                        + json.dumps(row["input"], ensure_ascii=False) + "\n")
            f.write("\nFirst turns from 9:00 on 10-20:\n\n")
            for row in first[ag]:
                f.write(f"- {row['t']} `{row['tool']}`: " + json.dumps(row["input"][:200], ensure_ascii=False) + "\n")
            f.write("\n")
    print("done", n, {a: seen[a] for a in AGENTS})


if __name__ == "__main__":
    main(*sys.argv[1:4])
