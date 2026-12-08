"""Full old and new memory for every rewrite in the two coding samples (added 2026-11-27, eval set step 1).
Unlike the coding files, lines are not cut at 500 characters, and each line carries its section (the nearest
heading above it). Positions are indexes into the non-blank lines, the same as `pos` in the coding keys.
Output: eval/rewrites_full.jsonl, one row per call: call_id, old [[pos, text, section, is_heading]], new [...].
Reads only the day files that can hold the sampled calls (pt_date and the next day, since files are by UTC day).
Usage: python -I scripts/eval_fetch.py data/derived/rewrites"""
import csv, datetime as dt, io, json, os, re, sys
import zstandard
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rewrite_calls import out_text, text_of, REPO  # noqa: E402
from memory_versions import nonblank  # noqa: E402

HEAD = re.compile(r"^(#{1,6}\s+\S.*|\*\*[^*]{2,120}\*\*:?|[A-Z][^.!?]{1,70}:|={3,}.*|-{3,})$")


def sectioned(lines):
    out, sec = [], ""
    for i, t in enumerate(lines):
        h = bool(HEAD.match(t))
        if h and not re.fullmatch(r"[-=]{3,}", t):
            sec = t
        out.append([i, t, "" if h else sec, h])
    return out


def main(d):
    want = set()
    for k in ("coding_key", "coding_all_key"):
        for l in open(os.path.join(d, k, "key.jsonl")):
            want.add(json.loads(l)["call_id"])
    days = set()
    for r in csv.DictReader(open(os.path.join(d, "rewrite_calls_distinct.csv"))):
        if r["call_id"] in want:
            p = dt.date.fromisoformat(r["pt_date"])
            days |= {p.isoformat(), (p + dt.timedelta(days=1)).isoformat()}
    from huggingface_hub import HfFileSystem
    fs = HfFileSystem()
    have = {p.split("/")[-1][:10] for p in fs.ls(REPO, detail=False)}
    os.makedirs(os.path.join(d, "eval"), exist_ok=True)

    def one(day):
        rows = []
        with fs.open(f"{REPO}/{day}.jsonl.zst", "rb") as fh:
            for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf-8"):
                if not any(w in line[:200] for w in want_pref):
                    continue
                r = json.loads(line)
                if r["id"] not in want:
                    continue
                inp = r["input"] if isinstance(r["input"], dict) else {}
                msgs = inp.get("messages") or inp.get("input") or inp.get("contents") or []
                t = msgs if isinstance(msgs, str) else text_of(msgs[0])
                a, b = t.find("<internal_memory>"), t.rfind("</internal_memory>")
                old = nonblank(t[a + len("<internal_memory>"):b])
                new = nonblank(out_text(r.get("output")))
                rows.append({"call_id": r["id"], "old": sectioned(old), "new": sectioned(new)})
        print(day, len(rows), flush=True)
        return rows

    want_pref = {w[:13] for w in want}
    from concurrent.futures import ThreadPoolExecutor
    got = {}
    with ThreadPoolExecutor(8) as ex:
        for rows in ex.map(one, sorted(days & have)):
            for r in rows:
                got.setdefault(r["call_id"], r)
    with open(os.path.join(d, "eval", "rewrites_full.jsonl"), "w") as fo:
        for r in got.values():
            fo.write(json.dumps(r) + "\n")
    print("got", len(got), "missing:", sorted(want - set(got)))

if __name__ == "__main__":
    main(sys.argv[1])
