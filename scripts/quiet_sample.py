"""Quiet-turn reading sample and refusal counts (approved by Greg 2026-11-25). One pass over
computer_use_turns.

1. Refusal turns per agent per Pacific day, by structure only (no words matched):
     anthropic   a message item with stop_reason == "refusal"
     responses   a content block of type "refusal"
     chat        a non-empty top-level "refusal" field, or finish_reason == "content_filter"
     gemini      a candidate with finishReason in SAFETY, PROHIBITED_CONTENT, BLOCKLIST, SPII, RECITATION
   Output refusals_agent_day.csv: agent, pt_date, turns, refusal_turns, quiet_refusal_turns, kinds.

2. Reading sample: for each agent-day in SAMPLE (chosen from loop dates and turn-structure counts only,
   before any turn text was read), a uniform random sample (reservoir, seed fixed) of K quiet turns
   (no tool call) that carry some visible text or reasoning. Quiet turns with nothing visible cannot be
   read; their share is in agent_day.csv (quiet_empty, quiet_reas_hidden).
   Output quiet_sample.jsonl: agent, pt_date, created_at, session_id, text, reasoning.

Usage: .venv/bin/python -I scripts/quiet_sample.py <out_dir>
"""
import collections, csv, gzip, json, os, random, sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shapes  # noqa: E402

REPO = "datasets/aidigestorg/ai-village"
PT = ZoneInfo("America/Los_Angeles")
LO, HI = "2026-09-01", "2026-11-23"
K = 25
SAMPLE = {
    "Claude Haiku 5.5": ["2026-10-20", "2026-11-06", "2026-11-23"],
    "Claude Haiku 4.5": ["2026-10-09", "2026-10-22", "2026-11-16"],
    "GPT-5.1": ["2026-10-14", "2026-10-28", "2026-11-12"],
    "GPT-5.6 Terra": ["2026-10-20", "2026-10-28", "2026-11-04"],
    "Claude Opus 4.7": ["2026-10-20", "2026-10-28", "2026-11-05"],
}
GEM_BLOCK = {"SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII", "RECITATION"}


def refusal_kind(m):
    items = m if isinstance(m, list) else [m] if isinstance(m, dict) else []
    for it in items:
        if not isinstance(it, dict):
            continue
        if it.get("stop_reason") == "refusal":
            return "anthropic"
        c = it.get("content")
        if isinstance(c, list) and any(isinstance(b, dict) and b.get("type") == "refusal" for b in c):
            return "responses"
        if isinstance(it.get("refusal"), str) and it["refusal"]:
            return "chat"
        if it.get("finish_reason") == "content_filter":
            return "chat"
        for ch in it.get("choices") or []:
            if isinstance(ch, dict) and (ch.get("finish_reason") == "content_filter" or
                                         ((ch.get("message") or {}).get("refusal"))):
                return "chat"
        for cand in it.get("candidates") or []:
            if isinstance(cand, dict) and cand.get("finishReason") in GEM_BLOCK:
                return "gemini"
    return None


def main(out):
    os.makedirs(out, exist_ok=True)
    from huggingface_hub import HfFileSystem
    fs = HfFileSystem()
    op = lambda n: gzip.open(fs.open(f"{REPO}/main-village/{n}.jsonl.gz", "rb"), "rt", encoding="utf-8")
    names = {}
    with op("agents") as fh:
        for l in fh:
            r = json.loads(l); names[r["id"]] = r["name"]
    sess = {}
    with op("computer_use_sessions") as fh:
        for l in fh:
            r = json.loads(l); sess[r["id"]] = names.get(r["agent_id"])
    print("sessions", len(sess), flush=True)
    want = {(a, d) for a, ds in SAMPLE.items() for d in ds}
    rng = random.Random(20261125)
    seen, res = collections.Counter(), collections.defaultdict(list)
    day = collections.defaultdict(collections.Counter)
    n = 0
    with op("computer_use_turns") as fh:
        for l in fh:
            n += 1
            if n % 500000 == 0:
                print("turns", n, flush=True)
            r = json.loads(l)
            ts = r.get("created_at")
            if not ts or not ("2026-08-31" <= str(ts)[:10] <= "2026-11-24"):
                continue
            ag = sess.get(r.get("session_id"))
            if ag is None:
                continue
            dt = datetime.fromisoformat(str(ts).replace(" ", "T")[:26]).replace(tzinfo=timezone.utc)
            pd_ = dt.astimezone(PT).date().isoformat()
            if not (LO <= pd_ <= HI):
                continue
            m = r.get("agent_messages")
            sh = shapes.inspect(m)
            quiet = r.get("agent_action") is None and not sh.tool
            rk = refusal_kind(m)
            c = day[(ag, pd_)]
            c["turns"] += 1
            if rk:
                c["refusal_turns"] += 1; c["kind_" + rk] += 1
                if quiet:
                    c["quiet_refusal_turns"] += 1
            if quiet and (ag, pd_) in want and (sh.text or sh.reas):
                key = (ag, pd_); seen[key] += 1
                rec = {"agent": ag, "pt_date": pd_, "created_at": str(ts), "session_id": r.get("session_id"),
                       "text": sh.text, "reasoning": sh.reas}
                if len(res[key]) < K:
                    res[key].append(rec)
                else:
                    j = rng.randrange(seen[key])
                    if j < K:
                        res[key][j] = rec
    with open(os.path.join(out, "refusals_agent_day.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["agent", "pt_date", "turns", "refusal_turns", "quiet_refusal_turns", "kinds"])
        for (ag, d), c in sorted(day.items()):
            kinds = ";".join(f"{k[5:]}={v}" for k, v in sorted(c.items()) if k.startswith("kind_"))
            w.writerow([ag, d, c["turns"], c["refusal_turns"], c["quiet_refusal_turns"], kinds])
    with open(os.path.join(out, "quiet_sample.jsonl"), "w") as f:
        for key in sorted(res):
            for rec in sorted(res[key], key=lambda x: x["created_at"]):
                f.write(json.dumps(rec) + "\n")
    print("readable quiet turns per sampled day:", dict(seen))
    print("done", n)


if __name__ == "__main__":
    main(sys.argv[1])
