"""Loop output inside memories before a rewrite (added 2026-11-27).
Some old memories hold long stretches of the agent's own output repeated in a loop (Kimi K2.6, 11-23: 1,244 of
1,645 lines, the same status message drafted and "sent" hundreds of times). Detection is structural, not by
keywords: a run of lines where some line repeats many times close together. Lines are compared by the start
of their normalized text (KEY characters). For each window of WIN consecutive non-blank lines, flag it when its
most frequent line occurs at least MAXREP times and its distinct share is below DISTINCT. Overlapping flagged windows merge into blocks. A whole section pasted twice repeats
each line only twice, so it is not flagged.
Per rewrite call (loop_memories.csv): call_id, old_lines, blocks, loop_lines (lines inside blocks),
loop_share, block_distinct (distinct lines inside blocks), block_kept (of those, how many appear word for word
in the new memory), top_line (most repeated line in the largest block, cut at 160 characters).
Also loop_blocks_sample.jsonl: the first 40 lines of the largest block of each flagged call, for reading.
Thresholds are a first guess, checked by reading flagged blocks and a sample of unflagged high-duplicate memories.
Usage: python -I scripts/loop_memories.py data/derived/rewrites"""
import csv, io, json, os, sys
from collections import Counter
import zstandard
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rewrite_calls import out_text, text_of, REPO  # noqa: E402
from memory_versions import nonblank  # noqa: E402

from format_norm import norm  # noqa: E402

WIN, MAXREP, DISTINCT, KEY = 60, 5, 0.75, 40


def eligible(k):
    """Leave out keys that repeat in ordinary memories: blank after normalizing, very short, URLs, paths,
    table rows, rules and separators, code-fence labels."""
    return len(k) >= 12 and not k.startswith(("http", "/", "~/", "|", "=", "-", "`", "text", "{", "}"))


def blocks(lines):
    """Lines are compared by the first KEY characters of their format-normalized text, so drafts of the same
    message that differ only near the end count as repeats."""
    keys = [norm(x)[:KEY] for x in lines]
    flagged = []
    for s in range(0, max(1, len(keys) - WIN + 1), 5):
        w = [k for k in keys[s:s + WIN] if eligible(k)]
        if len(keys[s:s + WIN]) < WIN:
            break
        if len(w) < WIN // 2:
            continue
        c = Counter(w)
        if c.most_common(1)[0][1] >= MAXREP and len(c) / len(w) < DISTINCT:
            flagged.append((s, s + WIN))
    out = []
    for a, b in flagged:
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def main(d):
    meta = {r["call_id"]: r for r in csv.DictReader(open(os.path.join(d, "rewrite_calls_distinct.csv")))}
    from huggingface_hub import HfFileSystem
    fs = HfFileSystem()
    days = sorted(p.split("/")[-1][:10] for p in fs.ls(REPO, detail=False))
    days = [x for x in days if "2026-09-01" <= x <= "2026-11-24"]
    pref = {c[:13] for c in meta}

    def one(day):
        rows, samples = [], []
        with fs.open(f"{REPO}/{day}.jsonl.zst", "rb") as fh:
            for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf-8"):
                if line[7:20] not in pref:
                    continue
                r = json.loads(line)
                if r["id"] not in meta:
                    continue
                inp = r["input"] if isinstance(r["input"], dict) else {}
                msgs = inp.get("messages") or inp.get("input") or inp.get("contents") or []
                t = msgs if isinstance(msgs, str) else text_of(msgs[0])
                a, b = t.find("<internal_memory>"), t.rfind("</internal_memory>")
                old = nonblank(t[a + len("<internal_memory>"):b])
                new = set(nonblank(out_text(r.get("output"))))
                bl = blocks(old)
                inside = [x for s, e in bl for x in old[s:e]]
                dist = set(inside)
                big = max(bl, key=lambda x: x[1] - x[0]) if bl else None
                top = Counter(old[big[0]:big[1]]).most_common(1)[0][0][:160] if big else ""
                rows.append([r["id"], len(old), len(bl), len(inside), round(len(inside) / len(old), 4) if old else "",
                             len(dist), len(dist & new), top])
                if big:
                    samples.append({"call_id": r["id"], "start": big[0], "end": big[1], "lines": old[big[0]:big[0] + 40]})
        print(day, len(rows), sum(1 for x in rows if x[2]), flush=True)
        return rows, samples

    from concurrent.futures import ThreadPoolExecutor
    allrows, allsamp, seen = [], [], set()
    with ThreadPoolExecutor(8) as ex:
        for rows, samp in ex.map(one, days):
            for x in rows:
                if x[0] not in seen:
                    seen.add(x[0]); allrows.append(x)
            allsamp += samp
    with open(os.path.join(d, "loop_memories.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["call_id", "agent", "pt_date", "period", "old_lines", "blocks", "loop_lines", "loop_share",
                    "block_distinct", "block_kept", "top_line"])
        for x in allrows:
            m = meta[x[0]]
            w.writerow([x[0], m["agent"], m["pt_date"], m["period"]] + x[1:])
    with open(os.path.join(d, "loop_blocks_sample.jsonl"), "w") as f:
        for s in {s["call_id"]: s for s in allsamp}.values():
            f.write(json.dumps(s) + "\n")
    print("calls", len(allrows), "flagged", sum(1 for x in allrows if x[2]))


if __name__ == "__main__":
    main(sys.argv[1])
