"""Per agent-day turn statistics and per-session timing, Sep 1 to Nov 24 2026 (Pacific days).

Structure only: no text is stored and no words are matched. Message shapes are read by shapes.inspect.

Per turn:
  tool      a tool call is present (agent_action set, or a tool call inside agent_messages)
  text_len  characters of visible message text
  reas_len  characters of visible reasoning; "hidden" when a reasoning block exposes no text
            (redacted or encrypted), which is unavailable, not zero

Synthetic session-start turns (the scaffold's opener, not model output) are identified by structure:
  the session's first turn (session created on or after 2026-08-31, so the true first turn is read),
  action mouse_move or screenshot, no visible text or reasoning, and either empty agent_messages or a
  placeholder (all-zero message or tool-call id, zero output tokens, or a Gemini response with no
  usageMetadata).
  boot      matches all of that: excluded from turn counts and gaps
  uncertain first turn with mouse_move/screenshot that fails the rest: kept, counted separately
  A model-generated mouse_move later in a session is never excluded.

Refusals (revised 2026-11-25, Greg): a turn with no tool call that carries a provider refusal marker
(shapes.refusal_kind) is a refusal_turn, not a quiet turn. Hidden reasoning on quiet turns with no
visible reasoning is split by mechanism (shapes.hidden_kinds) in quiet_hidden_* columns; a turn can
carry more than one mechanism.

Gaps: seconds between consecutive retained turns in the same session and the same Pacific day,
assigned to the later turn's day. Long gaps (over 300 s) are kept and reported as a share: they can be
pauses, slow tools, retries or interruptions. This is within-session cadence, not provider latency.

Outputs (in --out):
  agent_day.csv     agent_id, agent, pt_date, turns, boot, uncertain, quiet, quiet_empty,
                    quiet_text_med, quiet_text_p90, quiet_reas_n, quiet_reas_med, quiet_reas_hidden,
                    unknown_shape, gaps_n, gap_p50, gap_p90, gap_long_share
  session_turns.csv session_id, agent_id, session_created_at, first_turn, last_turn, turns, start_class
                    (every session with any turn read; turns 0 and empty first/last when only the opener exists)
  diagnostics.json  start-class counts by agent and month; unknown-shape example turn ids

Revised 2026-11-25 after a Codex review (Anthropic shape bug, bootstrap turns, pooled-duration speed
measure, dup column dropped).

Usage: .venv/bin/python -I scripts/turn_stats.py --out data/derived/turnstats
"""
import argparse, collections, csv, gzip, json, os, statistics, sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shapes  # noqa: E402

REPO = "datasets/aidigestorg/ai-village"
PT = ZoneInfo("America/Los_Angeles")
LO, HI = "2026-09-01", "2026-11-24"
READ_LO, READ_HI = "2026-08-31", "2026-11-25"
LONG_GAP = 300
HK = ['openai_encrypted', 'chat_encrypted', 'gemini_signature', 'anthropic_redacted', 'anthropic_empty']


def parse(ts):
    return datetime.fromisoformat(str(ts).replace(" ", "T")[:26]).replace(tzinfo=timezone.utc)


def pt_day(dt):
    return dt.astimezone(PT).date().isoformat()


def rows(fh):
    for line in fh:
        line = line.strip()
        if line:
            yield json.loads(line)


def placeholder(m):
    items = m if isinstance(m, list) else [m] if isinstance(m, dict) else []
    for it in items:
        if not isinstance(it, dict):
            continue
        if "candidates" in it and "usageMetadata" not in it:
            return True  # Gemini: every real response carries usageMetadata (56,082 of 56,082 event outputs)
        u = it.get("usage") or {}
        if u.get("output_tokens") == 0 or u.get("completion_tokens") == 0:
            return True
        ids = [it.get("id"), it.get("call_id")]
        ids += [tc.get("id") for tc in it.get("tool_calls") or [] if isinstance(tc, dict)]
        c = it.get("content")
        if isinstance(c, list):
            ids += [b.get("id") for b in c if isinstance(b, dict)]
        for i in ids:
            if isinstance(i, str) and i and set(i.split("_")[-1]) <= {"0"}:
                return True
    return False


def pct(xs, q):
    if not xs:
        return ""
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(q * len(xs)))]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/derived/turnstats")
    ap.add_argument("--local", help="read <name>.jsonl from this directory instead of Hugging Face (testing)")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    def op(name):
        if a.local:
            return open(os.path.join(a.local, f"{name}.jsonl"), encoding="utf-8")
        from huggingface_hub import HfFileSystem
        return gzip.open(HfFileSystem().open(f"{REPO}/main-village/{name}.jsonl.gz", "rb"), "rt", encoding="utf-8")

    with op("agents") as fh:
        names = {r["id"]: r["name"] for r in rows(fh)}
    sess, sess_ts = {}, {}
    with op("computer_use_sessions") as fh:
        for r in rows(fh):
            sess[r["id"]] = r["agent_id"]
            sess_ts[r["id"]] = r.get("created_at")
    print("sessions", len(sess), flush=True)

    # per session: list of (dt, tool, text_len, reas_len or None, hidden, unknown, action, start_sig)
    turns = collections.defaultdict(list)
    n = 0
    unknown_ex = collections.defaultdict(list)
    with op("computer_use_turns") as fh:
        for r in rows(fh):
            n += 1
            if n % 500000 == 0:
                print("turns read", n, flush=True)
            ts = r.get("created_at")
            if not ts or not (READ_LO <= str(ts)[:10] <= READ_HI):
                continue
            sid = r.get("session_id")
            if sid not in sess:
                continue
            m = r.get("agent_messages")
            sh = shapes.inspect(m)
            act = r.get("agent_action")
            action = act.get("action") if isinstance(act, dict) else None
            empty = m in ([], None, {}, "")
            sig = (action in ("mouse_move", "screenshot") and not sh.text and not sh.reas
                   and (empty or placeholder(m)))
            turns[sid].append((parse(ts), act is not None or sh.tool, len(sh.text),
                               len(sh.reas) if sh.reas else None, sh.hidden, sh.unknown, action, sig,
                               shapes.refusal_kind(m), frozenset(shapes.hidden_kinds(m))))
            if sh.unknown and len(unknown_ex[sess[sid]]) < 40:
                unknown_ex[sess[sid]].append(r.get("id"))
    print("turns total", n, flush=True)

    day = collections.defaultdict(lambda: {"turns": 0, "boot": 0, "uncertain": 0, "quiet": 0,
                                           "quiet_empty": 0, "qlen": [], "qreas": [], "qhid": 0,
                                           "unknown": 0, "gaps": [], "refusal": 0,
                                           "hk": collections.Counter()})
    start_counts = collections.Counter()
    sess_rows = []
    for sid, ts_list in turns.items():
        ts_list.sort(key=lambda t: t[0])
        aid = sess[sid]
        created = sess_ts.get(sid)
        full = bool(created) and str(created)[:10] >= READ_LO
        f = ts_list[0]
        if not full:
            start = "partial"
        elif f[7]:
            start = "boot"
        elif f[6] in ("mouse_move", "screenshot"):
            start = "uncertain"
        else:
            start = "model"
        start_counts[(names.get(aid), pt_day(f[0])[:7], start)] += 1
        kept = ts_list[1:] if start == "boot" else ts_list
        fd = pt_day(f[0])
        if LO <= fd <= HI:
            if start == "boot":
                day[(aid, fd)]["boot"] += 1
            elif start == "uncertain":
                day[(aid, fd)]["uncertain"] += 1
        prev = None
        for t in kept:
            dt, tool, tl, rl, hid, unk = t[:6]
            d = pt_day(dt)
            if LO <= d <= HI:
                c = day[(aid, d)]
                c["turns"] += 1
                c["unknown"] += unk
                if not tool and t[8]:
                    c["refusal"] += 1  # refusals are their own type, not quiet (Greg, 2026-11-25)
                elif not tool:
                    c["quiet"] += 1
                    c["qlen"].append(tl)
                    if tl == 0:
                        c["quiet_empty"] += 1
                    if rl is not None:
                        c["qreas"].append(rl)
                    elif hid:
                        c["qhid"] += 1
                        for k in t[9]:
                            c["hk"][k] += 1
                if prev is not None and pt_day(prev) == d:
                    c["gaps"].append((dt - prev).total_seconds())
            prev = dt
        sess_rows.append([sid, aid, created, kept[0][0].isoformat() if kept else "",
                          kept[-1][0].isoformat() if kept else "", len(kept), start])

    with open(os.path.join(a.out, "agent_day.csv"), "w", newline="") as fo:
        w = csv.writer(fo)
        w.writerow(["agent_id", "agent", "pt_date", "turns", "boot", "uncertain", "quiet", "quiet_empty",
                    "quiet_text_med", "quiet_text_p90", "quiet_reas_n", "quiet_reas_med",
                    "quiet_reas_hidden", "unknown_shape", "gaps_n", "gap_p50", "gap_p90", "gap_long_share",
                    "refusal_turns"] + ["quiet_hidden_" + k for k in HK])
        for (aid, d), c in sorted(day.items(), key=lambda kv: (names.get(kv[0][0], ""), kv[0][1])):
            g = c["gaps"]
            w.writerow([aid, names.get(aid), d, c["turns"], c["boot"], c["uncertain"], c["quiet"],
                        c["quiet_empty"],
                        statistics.median(c["qlen"]) if c["qlen"] else "", pct(c["qlen"], 0.9),
                        len(c["qreas"]), statistics.median(c["qreas"]) if c["qreas"] else "",
                        c["qhid"], c["unknown"], len(g),
                        round(statistics.median(g), 2) if g else "", round(pct(g, 0.9), 2) if g else "",
                        round(sum(x > LONG_GAP for x in g) / len(g), 4) if g else "",
                        c["refusal"]] + [c["hk"][k] for k in HK])
    with open(os.path.join(a.out, "session_turns.csv"), "w", newline="") as fo:
        w = csv.writer(fo)
        w.writerow(["session_id", "agent_id", "session_created_at", "first_turn", "last_turn", "turns",
                    "start_class"])
        w.writerows(sess_rows)
    diag = {"start_class": [{"agent": k[0], "month": k[1], "class": k[2], "n": v}
                            for k, v in sorted(start_counts.items(), key=lambda kv: str(kv[0]))],
            "unknown_shape_examples": {names.get(k, k): v for k, v in unknown_ex.items()}}
    with open(os.path.join(a.out, "diagnostics.json"), "w") as fo:
        json.dump(diag, fo, indent=1)
    print("done", flush=True)


if __name__ == "__main__":
    main()
