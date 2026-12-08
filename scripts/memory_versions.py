"""One row per memory version, measurements only (no text).

Streams agent_memories.jsonl (one row per consolidation, full memory each time) and compares each
version with the same agent's previous version.

Columns:
  agent_id, agent_name, id, created_at (UTC), pt_date (America/Los_Angeles session day),
  chars, lines (non-blank), headers (count of scaffold session headers),
  delta_chars (vs previous version), is_prefix (previous text is an exact prefix of this one),
  equal (identical to previous), strict_append (is_prefix and longer),
  shorter (fewer chars than previous),
  lines_kept (share of previous normalized non-blank lines still present, as a set; kept for continuity),
  lcs_kept (ordered retention: longest common subsequence of normalized non-blank lines / previous count),
  multiset_kept (unordered retention with multiplicity: sum of min counts / previous count),
  Normalization: strip each line and collapse runs of whitespace to one space. Lines are compared
  exactly after that (Greg approved line comparison 2026-11-25); no words or phrases are matched.
  These are textual measures, not evidence that meaning was kept.
  added_chars (length of the appended tail when is_prefix), added_repeat (share of the appended
  tail's non-blank lines that also appeared in the previous appended tail: near-duplicate notes),
  order_ok (0 if this row's timestamp is earlier than the agent's previous row: file not sorted)

Usage: python -I scripts/memory_versions.py <agent_memories.jsonl> <agents.jsonl> <out.csv>
"""
import csv, json, sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

PT = ZoneInfo("America/Los_Angeles")
HEADER = "PREVIOUS (NOW ENDED) SESSION"


def pt_date(ts):
    dt = datetime.fromisoformat(str(ts).replace(" ", "T")[:26]).replace(tzinfo=timezone.utc)
    return dt.astimezone(PT).date().isoformat()


def nonblank(text):
    return [" ".join(l.split()) for l in text.splitlines() if l.strip()]


def lcs_len(a, b):
    """LCS length of two line lists (Hunt-Szymanski: LIS over match positions; fast when lines repeat rarely)."""
    import bisect
    pos = {}
    for i, x in enumerate(a):
        pos.setdefault(x, []).append(i)
    tails = []
    for y in b:
        for i in reversed(pos.get(y, ())):
            k = bisect.bisect_left(tails, i)
            if k == len(tails):
                tails.append(i)
            else:
                tails[k] = i
    return len(tails)


def multiset_kept(a, b):
    from collections import Counter
    ca, cb = Counter(a), Counter(b)
    return sum(min(v, cb[k]) for k, v in ca.items())


def main(mem_path, agents_path, out_path):
    names = {}
    for l in open(agents_path):
        r = json.loads(l)
        names[r["id"]] = r.get("name")
    prev = {}       # agent -> (created_at, text, list of lines)
    prev_tail = {}  # agent -> set of lines in the previous appended tail
    cols = ["agent_id", "agent_name", "id", "created_at", "pt_date", "chars", "lines", "headers",
            "delta_chars", "is_prefix", "equal", "strict_append", "shorter", "lines_kept", "lcs_kept",
            "multiset_kept", "added_chars", "added_repeat", "order_ok"]
    n = bad = 0
    with open(mem_path) as fh, open(out_path, "w", newline="") as out:
        w = csv.writer(out)
        w.writerow(cols)
        for line in fh:
            r = json.loads(line)
            aid, ts, text = r.get("agent_id"), str(r.get("created_at")), r.get("content") or ""
            lines = nonblank(text)
            row = {"agent_id": aid, "agent_name": names.get(aid, ""), "id": r.get("id"),
                   "created_at": ts, "pt_date": pt_date(ts), "chars": len(text), "lines": len(lines),
                   "headers": text.count(HEADER), "order_ok": 1}
            p = prev.get(aid)
            if p:
                pts, ptext, plines = p
                if ts < pts:
                    row["order_ok"] = 0
                    bad += 1
                row["delta_chars"] = len(text) - len(ptext)
                row["is_prefix"] = int(text.startswith(ptext))
                row["equal"] = int(text == ptext)
                row["strict_append"] = int(row["is_prefix"] and len(text) > len(ptext))
                row["shorter"] = int(len(text) < len(ptext))
                lineset = set(lines)
                if plines:
                    row["lines_kept"] = round(sum(1 for x in plines if x in lineset) / len(plines), 4)
                    row["lcs_kept"] = round(lcs_len(plines, lines) / len(plines), 4)
                    row["multiset_kept"] = round(multiset_kept(plines, lines) / len(plines), 4)
                if row["is_prefix"]:
                    tail = set(nonblank(text[len(ptext):]))
                    row["added_chars"] = len(text) - len(ptext)
                    pt = prev_tail.get(aid)
                    if tail and pt is not None:
                        row["added_repeat"] = round(len(tail & pt) / len(tail), 4)
                    prev_tail[aid] = tail
                else:
                    prev_tail.pop(aid, None)
            prev[aid] = (ts, text, lines)
            w.writerow([row.get(c, "") for c in cols])
            n += 1
            if n % 20000 == 0:
                print(f"{n:,} rows, {bad} out of order", flush=True)
    print(f"done: {n:,} rows, {bad} out of order -> {out_path}")


if __name__ == "__main__":
    main(*sys.argv[1:4])
