"""List one agent's llm_calls in a time window with request shape (reading only).
Usage: python -I scripts/llm_calls_list.py <day.jsonl.zst> <agent_id> <from_iso> <to_iso>"""
import io, json, sys
import zstandard
path, aid, lo, hi = sys.argv[1:5]
with open(path, "rb") as fh:
    for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf-8"):
        r = json.loads(line)
        if r.get("agent_id") != aid or not (lo <= r["created_at"] <= hi):
            continue
        inp = r["input"] if isinstance(r["input"], dict) else {}
        msgs = inp.get("messages") or inp.get("input") or inp.get("contents") or []
        def txt(m):
            c = m.get("content") if isinstance(m, dict) else m
            if isinstance(c, list):
                c = " ".join(b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") in ("text", "input_text"))
            return c if isinstance(c, str) else ""
        tools = [t.get("name") for t in inp.get("tools") or []]
        print(r["created_at"], "msgs", len(msgs), "tools", len(tools), "| first:", txt(msgs[0])[:160].replace("\n", " ") if msgs else "",
              "| last:", txt(msgs[-1])[:220].replace("\n", " ") if msgs else "")
