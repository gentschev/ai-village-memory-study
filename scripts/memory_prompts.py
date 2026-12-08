"""Extract the scaffold's memory prompts from llm_calls, by position in the call sequence (no text matching):
  append prompt   the final user message of the call that directly follows a call whose output called
                  `consolidate`, in the same computer-use session
  rewrite prompt  calls with no tools and a single message (the memory rewrite runs as a standalone call);
                  (the agent's memory is embedded in it, so only its first and last 2,000 characters are written)
Templates are grouped by text with digits collapsed; one example per template per day is written.
Usage: python -I scripts/memory_prompts.py <out_dir> <day.jsonl.zst>...
"""
import collections, io, json, os, re, sys
import zstandard
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shapes

def text_of(m):
    c = m.get("content") if isinstance(m, dict) else None
    if isinstance(c, list):
        c = "\n".join(b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") in ("text", "input_text"))
    if c is None and isinstance(m, dict) and "parts" in m:
        c = "\n".join(p.get("text", "") for p in m["parts"] if isinstance(p, dict))
    return c if isinstance(c, str) else ""

def main(out, paths):
    os.makedirs(out, exist_ok=True)
    for p in paths:
        day = os.path.basename(p)[:10]
        calls = collections.defaultdict(list)
        rewrites = collections.Counter(); rew_ex = {}
        with open(p, "rb") as fh:
            for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf-8"):
                r = json.loads(line)
                inp = r["input"] if isinstance(r["input"], dict) else {}
                msgs = inp.get("messages") or inp.get("input") or inp.get("contents") or []
                if not isinstance(msgs, list):
                    continue
                if not inp.get("tools") and len(msgs) == 1:
                    t = text_of(msgs[0]); key = re.sub(r"\d+", "#", t[-600:])
                    rewrites[key] += 1; rew_ex.setdefault(key, (r["agent_id"], t))
                    continue
                last = msgs[-1] if msgs else {}
                calls[r.get("computer_use_session_id")].append((r["created_at"], "consolidate" in shapes.tool_names(r.get("output")), text_of(last)))
        app = collections.Counter(); app_ex = {}
        for sid, cs in calls.items():
            cs.sort()
            for a, b in zip(cs, cs[1:]):
                if a[1]:
                    key = re.sub(r"\d+", "#", b[2][:400]); app[key] += 1; app_ex.setdefault(key, b[2])
        with open(os.path.join(out, f"{day}.md"), "w") as f:
            f.write(f"# Memory prompts, {day}\n\n## Append step (call after a consolidate call)\n\n")
            for k, n in app.most_common(5):
                f.write(f"### {n} calls\n\n```\n{app_ex[k][:4000]}\n```\n\n")
            f.write("## Standalone one-message calls without tools (rewrite step)\n\n")
            for k, n in rewrites.most_common(5):
                t = rew_ex[k][1]
                f.write(f"### {n} calls, {len(t)} chars; first and last 2,000 characters\n\n```\n{t[:2000]}\n...\n{t[-2000:]}\n```\n\n")
        print(day, "append templates", len(app), sum(app.values()), "| rewrite templates", len(rewrites), sum(rewrites.values()), flush=True)

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
