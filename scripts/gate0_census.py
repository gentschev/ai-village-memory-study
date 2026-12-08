"""Gate 0 census: was each rewrite reply saved as the agent's memory? (added 2026-11-29; low-memory design
after the 11-28 version held whole saved memories for every agent and ran the machine out of memory).

Inputs: <d>/texts/*.jsonl.zst (rewrite_texts.py) and data/hf_all/main-village/agent_memories.jsonl (every saved
memory version). Lines are compared as sets of normalized non-blank lines (memory_versions.nonblank), held as
8-byte hashes, so memory use is a few hundred MB.

Per rewrite call, the best-matching saved version of the same agent saved 0 to 60 minutes after the call
(fewest reply lines missing plus saved lines added):
  exact          saved version has exactly the reply's lines
  reply+added    every reply line saved, plus lines the reply did not have (platform headers or appended notes)
  reply-changed  some reply lines missing from the best match
  none           no saved version of that agent in the window
Also per call: empty reply; old memory re-saved within 24 hours after the call (old_resaved_24h, the platform
keeping or restoring the old memory). Episodes: calls of one agent with the same old memory within 3 hours are
one rewrite request and its retries; the accepted reply is the first call in it whose reply was saved.
Saved versions are streamed; only those inside a call window are hashed.

Outputs under <d>/gate0/: calls.csv, examples.jsonl (added and missing lines for up to 400 non-exact calls),
summary.txt.
Usage: python -I scripts/gate0_census.py data/derived/rewrites"""
import bisect, collections, csv, datetime as dt, glob, hashlib, io, json, os, random, sys
import numpy as np
import zstandard
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from memory_versions import nonblank  # noqa: E402

MEM = "data/hf_all/main-village/agent_memories.jsonl"
WIN = dt.timedelta(minutes=60)
REV = dt.timedelta(hours=24)


def ts(s):
    return dt.datetime.fromisoformat(s.replace("Z", "").replace(" ", "T")[:26])


def h(s):
    return int.from_bytes(hashlib.blake2b(s.encode(), digest_size=8).digest(), "little")


def hashes(text):
    return np.unique(np.fromiter((h(x) for x in nonblank(text)), dtype=np.uint64))


def whole(text):
    return h("\n".join(nonblank(text)))


def period(pt):
    return "A" if pt <= "2026-10-06" else "B" if pt <= "2026-10-27" else "C"


def main(d):
    out = os.path.join(d, "gate0")
    os.makedirs(out, exist_ok=True)
    pmap = {r["call_id"]: r["pt_date"] for r in csv.DictReader(open(os.path.join(d, "rewrite_calls.csv")))}
    calls = {}  # call_id -> dict
    by_agent = collections.defaultdict(list)  # agent_id -> [(t, call_id)]
    for f in sorted(glob.glob(os.path.join(d, "texts", "*.jsonl.zst"))):
        with open(f, "rb") as fh:
            for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf-8"):
                r = json.loads(line)
                t = ts(r["created_at"])
                calls[r["call_id"]] = {"agent_id": r["agent_id"], "agent": r["agent"], "t": t,
                                       "pt": pmap.get(r["call_id"], ""), "reply": hashes(r["new"]),
                                       "empty": not r["new"].strip(), "old_whole": whole(r["old"]),
                                       "best": None, "resaved": False}
                by_agent[r["agent_id"]].append((t, r["call_id"]))
    for v in by_agent.values():
        v.sort()
    times = {a: [t for t, _ in v] for a, v in by_agent.items()}
    print("calls", len(calls), flush=True)
    lo, hi = "2026-09-01", "2026-11-25"
    seen = inwin = 0
    with open(MEM) as fm:
        for line in fm:
            seen += 1
            k = line.rfind('"created_at": "')
            ca = line[k + 15:line.find('"', k + 15)]
            if not (lo <= ca[:10] <= hi):
                continue
            i = line.find('"agent_id": "')
            aid = line[i + 13:i + 49]
            if aid not in times:
                continue
            st = ts(ca)
            tl = times[aid]
            j0 = bisect.bisect_left(tl, st - REV)
            j1 = bisect.bisect_right(tl, st)
            if j0 == j1:
                continue
            r = json.loads(line)
            content = r.get("content") or ""
            sh = None
            sw = whole(content)
            for t, cid in by_agent[aid][j0:j1]:
                c = calls[cid]
                if sw == c["old_whole"] and st > t:
                    c["resaved"] = True
                if st - t > WIN or c["empty"]:
                    continue
                if sh is None:
                    sh = hashes(content); inwin += 1
                miss = int(np.count_nonzero(~np.isin(c["reply"], sh, assume_unique=True)))
                extra = int(np.count_nonzero(~np.isin(sh, c["reply"], assume_unique=True)))
                key = (miss + extra, st)
                if c["best"] is None or key < c["best"][0]:
                    c["best"] = (key, r["id"], st, miss, extra)
            if seen % 200000 == 0:
                print("memory rows", seen, "in window", inwin, flush=True)
    # episodes: same agent, same old memory, within 3 hours of the episode's first call
    ep = {}
    for aid, v in by_agent.items():
        open_eps = {}
        for t, cid in v:
            ow = calls[cid]["old_whole"]
            if ow in open_eps and t - open_eps[ow][1] <= dt.timedelta(hours=3):
                ep[cid] = open_eps[ow][0]
            else:
                open_eps[ow] = (cid, t); ep[cid] = cid
    rows = []
    for cid, c in calls.items():
        b = c["best"]
        if c["empty"]:
            status = "empty reply"
        elif b is None:
            status = "none"
        elif b[3] == 0 and b[4] == 0:
            status = "exact"
        elif b[3] == 0:
            status = "reply+added"
        else:
            status = "reply-changed"
        rows.append({"call_id": cid, "agent": c["agent"], "created_at": c["t"].isoformat(), "pt_date": c["pt"],
                     "period": period(c["pt"]) if c["pt"] else "", "status": status,
                     "reply_lines": len(c["reply"]), "missing": b[3] if b else "", "added": b[4] if b else "",
                     "saved_id": b[1] if b else "", "lag_s": int((b[2] - c["t"]).total_seconds()) if b else "",
                     "old_resaved_24h": int(c["resaved"]), "episode": ep[cid]})
    rows.sort(key=lambda x: x["created_at"])
    first_ok = {}
    for x in rows:
        if x["status"] in ("exact", "reply+added", "reply-changed") and x["episode"] not in first_ok:
            first_ok[x["episode"]] = x["call_id"]
    for x in rows:
        x["accepted"] = int(first_ok.get(x["episode"]) == x["call_id"])
    with open(os.path.join(out, "calls.csv"), "w", newline="") as fo:
        w = csv.DictWriter(fo, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    # summary
    lines = [f"rewrite calls {len(rows)}; memory rows read {seen}; saved versions hashed {inwin}"]
    for p in ("A", "B", "C", ""):
        cnt = collections.Counter(x["status"] for x in rows if x["period"] == p)
        if cnt:
            lines.append(f"period {p or '?'}: {sum(cnt.values())} calls " + ", ".join(f"{k} {v}" for k, v in cnt.most_common()))
    eps = collections.Counter(x["episode"] for x in rows)
    lines.append(f"episodes {len(eps)}; with retries {sum(1 for v in eps.values() if v > 1)}; "
                 f"with no saved reply {sum(1 for e in eps if e not in first_ok)}")
    lines.append(f"old memory re-saved within 24h: {sum(x['old_resaved_24h'] for x in rows)} calls")
    lag = sorted(x["lag_s"] for x in rows if x["lag_s"] != "")
    if lag:
        lines.append(f"lag to saved version, seconds: median {lag[len(lag)//2]}, 90th {lag[int(len(lag)*.9)]}")
    open(os.path.join(out, "summary.txt"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))
    # examples for non-exact calls: saved lines the reply lacked are fetched by a second short pass
    rng = random.Random(1129)
    pick = [x for x in rows if x["status"] in ("reply+added", "reply-changed")]
    pick = rng.sample(pick, min(400, len(pick)))
    json.dump([{k: x[k] for k in ("call_id", "agent", "period", "status", "missing", "added", "saved_id")} for x in pick],
              open(os.path.join(out, "examples_todo.json"), "w"))


if __name__ == "__main__":
    main(sys.argv[1])
