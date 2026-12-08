"""Duplicate-aware retention for every memory rewrite (added 2026-11-26). Some old memories hold the same
line many times (whole sections pasted twice); a rewrite that removes the extra copies kept the content,
but the multiset count in rewrite_calls.csv counts each removed copy as a line not kept.
Per call (rewrite_distinct.csv): call_id, old_lines, old_distinct, distinct_kept (distinct old lines that
appear word for word in the new memory), distinct_kept_share.
Also saves the new memory (normalized non-blank lines) of every rewrite in the two coding samples
(coding_key/key.jsonl, coding_all_key/key.jsonl) to newmem_sample.jsonl, for the reworded-or-deleted step.
Same call selection as rewrite_calls.py.
Usage: python -I scripts/rewrite_distinct.py data/derived/rewrites"""
import csv, io, json, os, sys
import zstandard
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rewrite_calls import out_text, text_of, REPO  # noqa: E402
from memory_versions import nonblank  # noqa: E402


def main(d, lo="2026-09-01", hi="2026-11-23"):
    from huggingface_hub import HfFileSystem
    fs = HfFileSystem()
    want = set()
    for k in ("coding_key", "coding_all_key"):
        for l in open(os.path.join(d, k, "key.jsonl")):
            want.add(json.loads(l)["call_id"])
    days = sorted(p.split("/")[-1][:10] for p in fs.ls(REPO, detail=False))
    days = [x for x in days if lo <= x <= hi]
    w = csv.writer(open(os.path.join(d, "rewrite_distinct.csv"), "w", newline=""))
    w.writerow(["call_id", "old_lines", "old_distinct", "distinct_kept", "distinct_kept_share"])
    fn = open(os.path.join(d, "newmem_sample.jsonl"), "w")
    for day in days:
        n = 0
        with fs.open(f"{REPO}/{day}.jsonl.zst", "rb") as fh:
            for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf-8"):
                r = json.loads(line)
                inp = r["input"] if isinstance(r["input"], dict) else {}
                msgs = inp.get("messages") or inp.get("input") or inp.get("contents") or []
                if inp.get("tools") or (inp.get("config") or {}).get("tools"):
                    continue
                if isinstance(msgs, str):
                    t = msgs
                elif isinstance(msgs, list) and len(msgs) == 1:
                    t = text_of(msgs[0])
                else:
                    continue
                a, b = t.find("<internal_memory>"), t.rfind("</internal_memory>")
                if a < 0 or b < 0:
                    continue
                ol = nonblank(t[a + len("<internal_memory>"):b])
                nl = nonblank(out_text(r.get("output")))
                so, sn = set(ol), set(nl)
                k = len(so & sn)
                w.writerow([r["id"], len(ol), len(so), k, round(k / len(so), 4) if so else ""])
                if r["id"] in want:
                    fn.write(json.dumps({"call_id": r["id"], "new": nl}) + "\n")
                n += 1
        print(day, n, flush=True)
    fn.close()


if __name__ == "__main__":
    main(*sys.argv[1:4])
