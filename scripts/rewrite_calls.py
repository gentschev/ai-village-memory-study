"""Memory rewrite calls from llm_calls, 2026-09-01 to 2026-11-23 (approved by Greg 2026-11-26).

A rewrite call is a request with no tools and a single message (or, for Gemini, a single prompt string) whose instruction (the text after the last
</internal_memory>) is the scaffold's rewrite template ("Your memory is getting too large"); the old
memory is the text between the first <internal_memory> and the last </internal_memory>; the new memory
is the visible text of the output (out_text: Claude rewrite outputs are a bare block list). Size targets are read from the template's fixed
sentences ("Aim for N characters|words", "doesn't exceed N", "at least N", "must be at most N words").

Per call (rewrite_calls.csv): call_id, agent, created_at, pt_date, model, template_ok, old_chars,
old_lines, new_chars, new_words, new_lines, aim_n, aim_unit, max_n, max_unit, floor_n, floor_unit, hard_max_words,
lcs_kept (ordered line retention, LCS of normalized non-blank lines / old lines), multiset_kept,
dropped_lines, added_lines.
Line samples (rewrite_lines.jsonl), for later rubric coding: up to 40 dropped lines (old lines with no
match in the new memory, as a multiset) and up to 40 kept lines, chosen at random with a fixed seed,
each cut to 500 characters, with its position in the old memory.

Usage: python -I scripts/rewrite_calls.py <out_dir> [first_day last_day]
"""
import collections, csv, io, json, os, random, re, sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import zstandard

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shapes  # noqa: E402
from memory_versions import nonblank, lcs_len, multiset_kept  # noqa: E402

REPO = "datasets/aidigestorg/ai-village/main-village/llm_calls"
PT = ZoneInfo("America/Los_Angeles")
NUM = r"([\d,]+)"


def num(rx, s):
    m = re.search(rx, s)
    return (int(m.group(1).replace(",", "")), m.group(2) if m.lastindex and m.lastindex > 1 else "words") if m else ("", "")


def text_of(m):
    c = m.get("content") if isinstance(m, dict) else None
    if isinstance(c, list):
        c = "\n".join(b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") in ("text", "input_text"))
    if c is None and isinstance(m, dict) and "parts" in m:
        c = "\n".join(p.get("text", "") for p in m["parts"] if isinstance(p, dict))
    return c if isinstance(c, str) else ""


def out_text(o):
    """New memory text. Claude rewrite outputs are stored as a bare list of content blocks whose text
    blocks are top-level ([{"type": "thinking", ...}, {"type": "text", "text": ...}]); take the text blocks.
    Anything else goes through shapes.inspect."""
    if isinstance(o, list) and o and all(isinstance(b, dict) for b in o) and any(isinstance(b.get("text"), str) and b.get("type") in (None, "text") for b in o) \
            and not any(b.get("type") in ("message", "reasoning") or "candidates" in b or "choices" in b for b in o):
        return "\n".join(b["text"] for b in o if "text" in b and b.get("type") in (None, "text") and isinstance(b["text"], str))
    return shapes.inspect(o).text


def main(out, lo="2026-09-01", hi="2026-11-23"):
    from huggingface_hub import HfFileSystem
    fs = HfFileSystem()
    os.makedirs(out, exist_ok=True)
    names = {}
    for l in open("data/hf_all/main-village/agents.jsonl"):
        x = json.loads(l); names[x["id"]] = x["name"]
    days = sorted(p.split("/")[-1][:10] for p in fs.ls(REPO, detail=False))
    days = [d for d in days if lo <= d <= hi]
    rng = random.Random(20261126)
    fc = open(os.path.join(out, "rewrite_calls.csv"), "w", newline="")
    w = csv.writer(fc)
    w.writerow(["call_id", "agent", "created_at", "pt_date", "model", "template_ok", "old_chars", "old_lines",
                "new_chars", "new_words", "new_lines", "aim_n", "aim_unit", "max_n", "max_unit", "floor_n", "floor_unit",
                "hard_max_words", "lcs_kept", "multiset_kept", "dropped_lines", "added_lines"])
    fl = open(os.path.join(out, "rewrite_lines.jsonl"), "w")
    for d in days:
        n = 0
        with fs.open(f"{REPO}/{d}.jsonl.zst", "rb") as fh:
            for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf-8"):
                r = json.loads(line)
                inp = r["input"] if isinstance(r["input"], dict) else {}
                msgs = inp.get("messages") or inp.get("input") or inp.get("contents") or []
                if inp.get("tools") or (inp.get("config") or {}).get("tools"):
                    continue
                if isinstance(msgs, str):  # Gemini rewrite requests send the whole prompt as one string
                    t = msgs
                elif isinstance(msgs, list) and len(msgs) == 1:
                    t = text_of(msgs[0])
                else:
                    continue
                a, b = t.find("<internal_memory>"), t.rfind("</internal_memory>")
                if a < 0 or b < 0:
                    continue
                old = t[a + len("<internal_memory>"):b]
                instr = t[b:]
                ok = "Your memory is getting too large" in instr
                new = out_text(r.get("output"))
                ol, nl = nonblank(old), nonblank(new)
                aim = num(r"Aim for " + NUM + r" (characters|words)", instr)
                mx = num(r"doesn't exceed " + NUM + r" (characters|words)", instr)
                fl_ = num(r"at least " + NUM + r" (characters|words)", instr)
                hard = num(r"must be at most " + NUM + r" words", instr)[0]
                dt = datetime.fromisoformat(r["created_at"].replace(" ", "T")[:26]).replace(tzinfo=timezone.utc)
                cn = collections.Counter(nl)
                dropped, kept = [], []
                for i, x in enumerate(ol):
                    if cn[x] > 0:
                        cn[x] -= 1; kept.append((i, x))
                    else:
                        dropped.append((i, x))
                added = max(0, len(nl) - (len(ol) - len(dropped)))
                w.writerow([r["id"], names.get(r.get("agent_id"), r.get("agent_id")), r["created_at"],
                            dt.astimezone(PT).date().isoformat(), inp.get("model"), int(ok), len(old), len(ol),
                            len(new), len(new.split()), len(nl), aim[0], aim[1], mx[0], mx[1], fl_[0], fl_[1], hard,
                            round(lcs_len(ol, nl) / len(ol), 4) if ol and nl else "",
                            round(multiset_kept(ol, nl) / len(ol), 4) if ol and nl else "",
                            len(dropped), added])
                fl.write(json.dumps({"call_id": r["id"], "agent": names.get(r.get("agent_id")), "pt_date":
                                     dt.astimezone(PT).date().isoformat(), "old_lines": len(ol),
                                     "dropped": [(i, x[:500]) for i, x in rng.sample(dropped, min(40, len(dropped)))],
                                     "kept": [(i, x[:500]) for i, x in rng.sample(kept, min(40, len(kept)))]}) + "\n")
                n += 1
        print(d, n, flush=True)
    fc.close(); fl.close()


if __name__ == "__main__":
    main(*sys.argv[1:4])
