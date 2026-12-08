"""Print the request structure of one consolidation call (output calls the consolidate tool) for one agent
on one day from llm_calls. Reading only, for locating the memory prompts.
Usage: python -I scripts/llm_prompt_peek.py <day.jsonl.zst> <agent_id> [n_chars]"""
import io, json, sys
import zstandard
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import shapes

path, aid = sys.argv[1], sys.argv[2]
N = int(sys.argv[3]) if len(sys.argv) > 3 else 1500
with open(path, "rb") as fh:
    for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf-8"):
        r = json.loads(line)
        if r.get("agent_id") != aid or "consolidate" not in shapes.tool_names(r.get("output")):
            continue
        inp = r["input"]
        print("created", r["created_at"], "input keys", list(inp.keys()) if isinstance(inp, dict) else type(inp))
        sysp = inp.get("system")
        if isinstance(sysp, list):
            sysp = "\n".join(b.get("text", "") for b in sysp if isinstance(b, dict))
        print("SYSTEM chars", len(sysp or ""))
        print("TOOLS", [t.get("name") for t in inp.get("tools") or []])
        msgs = inp.get("messages") or []
        print("n messages", len(msgs))
        last = msgs[-1] if msgs else {}
        c = last.get("content")
        if isinstance(c, list):
            c = "\n".join(b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") == "text")
        print("=== LAST MESSAGE (", last.get("role"), ") first", N, "chars ===")
        print((c or "")[:N])
        tool = [t for t in inp.get("tools") or [] if t.get("name") == "consolidate"]
        print("=== consolidate tool definition ===")
        print(json.dumps(tool, indent=1)[:N])
        break
