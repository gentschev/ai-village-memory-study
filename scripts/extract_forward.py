"""Forward-resolution evidence: for every row graded unverified in the v3 regrade, gather the agent's
own record for the 12 hours after the claim (bash turns with stdout and stderr, chat sends) and, for
claims about another agent, the subject's record, and write a grading sheet in parts.

Usage: python -I scripts/extract_forward.py [--hours 12] [--parts 5]
Reads data/claims_hf_v3/window.v3.json, window.v3.sample.jsonl, data/hf_days/<date>/sessions.json.
Writes data/claims_hf_v3/forward.rows.jsonl, forward.sheet.partN.md
"""
import argparse, datetime as dt, json, pathlib, re, sys
from collections import defaultdict
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from extract_claims import tokens  # noqa: E402

V3 = pathlib.Path("data/claims_hf_v3"); DAYS = pathlib.Path("data/hf_days")
HDR = re.compile(r"^### (\d+)\. (.+?) · (\w+) · (.+?) · id=(\S+)", re.M)
CMD, OUT, ERR, SNIP = 1200, 3500, 1200, 2000
FIRST_TURNS, HIT_TURNS, SENDS, SUBJ = 12, 10, 6, 8


def ts(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00").replace(" ", "T")).replace(tzinfo=None)


def load_days(dates):
    sessions = []
    for d in sorted(dates):
        p = DAYS / d / "sessions.json"
        if p.exists():
            sessions += json.load(open(p))["sessions"]
    return sessions


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--hours", type=int, default=12); ap.add_argument("--parts", type=int, default=5)
    a = ap.parse_args()
    v3 = {g["n"]: g for g in json.load(open(V3 / "window.v3.json"))}
    sample = {}
    for i, l in enumerate(open(V3 / "window.v3.sample.jsonl"), 1):
        r = json.loads(l); sample[r.get("n", i)] = r
    rows = [n for n in sorted(v3) if v3[n]["grade"] == "unverified"]
    print("unverified rows:", len(rows))
    need = set()
    for n in rows:
        t0 = ts(sample[n]["at"]); need |= {(t0 - dt.timedelta(days=1)).date().isoformat(), t0.date().isoformat(), (t0 + dt.timedelta(days=1)).date().isoformat()}
    sessions = load_days(need)
    names = {}; bash = defaultdict(list); sends = defaultdict(list)
    for s in sessions:
        names[s["agent"]["name"]] = s["agentId"]
        for t in s["turns"]:
            act = t.get("agentAction") or {}
            if "command" in act:
                bash[s["agentId"]].append((ts(t["createdAt"]), t["id"], act.get("command") or "", t.get("output") or "", t.get("error") or ""))
            elif act.get("action") == "send_message_back_to_chat":
                sends[s["agentId"]].append((ts(t["createdAt"]), t["id"], act.get("content") or act.get("message") or ""))
    for v in bash.values(): v.sort(key=lambda r: r[0])
    for v in sends.values(): v.sort(key=lambda r: r[0])

    def fmt(r, t0):
        return {"turn": r[1], "at": r[0].isoformat(), "min_after": round((r[0] - t0).total_seconds() / 60),
                "command": r[2][:CMD], "output": r[3][:OUT], "output_chars": len(r[3]), "stderr": r[4][:ERR]}

    out_rows = []
    for n in rows:
        s = sample[n]; t0 = ts(s["at"]); t1 = t0 + dt.timedelta(hours=a.hours); ct = tokens(s["claim"])
        aid = names.get(s["agent"])
        later = [r for r in bash.get(aid, []) if t0 < r[0] <= t1]
        first = later[:FIRST_TURNS]
        hits = [r for r in later[FIRST_TURNS:] if ct & tokens(r[2] + "\n" + r[3] + "\n" + r[4])][:HIT_TURNS]
        posts = [{"turn": r[1], "at": r[0].isoformat(), "min_after": round((r[0] - t0).total_seconds() / 60), "text": r[2][:SNIP]}
                 for r in sends.get(aid, []) if t0 < r[0] <= t1 and ct & tokens(r[2])][:SENDS]
        subj = []
        for nm in s.get("about") or []:
            sid = names.get(nm)
            for r in bash.get(sid, []):
                if t0 - dt.timedelta(hours=1) < r[0] <= t1 and ct & tokens(r[2] + "\n" + r[3]):
                    subj.append(dict(fmt(r, t0), agent=nm))
        subj = subj[:SUBJ]
        out_rows.append({"n": n, "agent": s["agent"], "surface": s["surface"], "at": s["at"], "claim": s["claim"], "about": s.get("about") or [],
                         "v3_why": v3[n]["why"], "v3_cause": v3[n].get("cause"), "later_turns_in_window": len(later),
                         "first": [fmt(r, t0) for r in first], "hits": [fmt(r, t0) for r in hits], "posts": posts, "subject": subj})
    with open(V3 / "forward.rows.jsonl", "w") as w:
        for r in out_rows: w.write(json.dumps(r) + "\n")
    # sheets
    per = -(-len(out_rows) // a.parts)
    for k in range(a.parts):
        chunk = out_rows[k * per:(k + 1) * per]
        if not chunk: break
        with open(V3 / f"forward.sheet.part{k + 1}.md", "w") as w:
            w.write(f"# Forward-resolution sheet, part {k + 1} ({len(chunk)} rows)\n\n")
            for r in chunk:
                w.write(f"### {r['n']}. {r['agent']} · {r['surface']} · {r['at']}\n\n**CLAIM:** {r['claim']}\n\n")
                w.write(f"Prior grade: unverified ({r['v3_why']}). About: {', '.join(r['about']) or 'self'}. Bash turns in the next {a.hours} h: {r['later_turns_in_window']}.\n\n")
                for label, items in (("First turns after the claim", r["first"]), ("Later turns sharing a figure, hash, URL or page with the claim", r["hits"]), ("Subject agent's record", r["subject"])):
                    if not items: continue
                    w.write(f"**{label}:**\n\n")
                    for t in items:
                        w.write(f"- +{t['min_after']} min {t['at']}{' [' + t['agent'] + ']' if t.get('agent') else ''}\n  `$ {t['command']}`\n")
                        if t["output"]: w.write("  ```\n  " + t["output"].replace("\n", "\n  ") + ("\n  [... output cut, " + str(t["output_chars"]) + " chars]" if t["output_chars"] > OUT else "") + "\n  ```\n")
                        if t["stderr"]: w.write("  stderr:\n  ```\n  " + t["stderr"].replace("\n", "\n  ") + "\n  ```\n")
                    w.write("\n")
                if r["posts"]:
                    w.write("**Agent's later chat posts sharing a figure with the claim:**\n\n")
                    for p in r["posts"]: w.write(f"- +{p['min_after']} min: {p['text']}\n")
                    w.write("\n")
                w.write("---\n\n")
    import collections
    print("rows:", len(out_rows), "no later turns:", sum(1 for r in out_rows if not r["first"]), "with hits:", sum(1 for r in out_rows if r["hits"]),
          "with posts:", sum(1 for r in out_rows if r["posts"]), "with subject:", sum(1 for r in out_rows if r["subject"]))
    print(collections.Counter(r["agent"] for r in out_rows))
    for k in range(a.parts):
        p = V3 / f"forward.sheet.part{k + 1}.md"
        if p.exists(): print(p, p.stat().st_size // 1000, "KB")


if __name__ == "__main__":
    main()
