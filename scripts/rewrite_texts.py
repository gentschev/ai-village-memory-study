"""Full text of every memory rewrite call, saved locally (added 2026-11-29, Gate 0 census and production sample).
Same call selection as rewrite_calls.py. One zstd-compressed JSON-lines file per UTC day under <out>/texts/,
one row per call: call_id, agent_id, agent, created_at, model, pre (prompt text before <internal_memory>: the
overview), old (the old memory), instr (prompt text from </internal_memory> on), new (visible reply text),
out_meta (stop or finish reason fields when the output has them).
One pass over the llm_calls day files on Hugging Face; later steps read only these local files.
Usage: python -I scripts/rewrite_texts.py data/derived/rewrites [first_day last_day]"""
import io, json, os, sys
from concurrent.futures import ThreadPoolExecutor
import zstandard
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rewrite_calls import out_text, text_of, REPO  # noqa: E402


def meta_of(o):
    if isinstance(o, dict):
        return {k: o[k] for k in ("stop_reason", "finish_reason", "status", "incomplete_details") if k in o}
    return {}


def main(d, lo="2026-09-01", hi="2026-11-23"):
    from huggingface_hub import HfFileSystem
    fs = HfFileSystem()
    out = os.path.join(d, "texts")
    os.makedirs(out, exist_ok=True)
    names = {}
    for l in open("data/hf_all/main-village/agents.jsonl"):
        x = json.loads(l); names[x["id"]] = x["name"]
    days = sorted(p.split("/")[-1][:10] for p in fs.ls(REPO, detail=False))
    days = [x for x in days if lo <= x <= hi]

    def one(day):
        dest = os.path.join(out, f"{day}.jsonl.zst")
        if os.path.exists(dest):
            return day, -1
        n = 0
        tmp = dest + ".part"
        with open(tmp, "wb") as fo, zstandard.ZstdCompressor(level=6).stream_writer(fo) as zw, \
                fs.open(f"{REPO}/{day}.jsonl.zst", "rb") as fh:
            for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf-8"):
                if "<internal_memory>" not in line:
                    continue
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
                o = r.get("output")
                row = {"call_id": r["id"], "agent_id": r.get("agent_id"), "agent": names.get(r.get("agent_id")),
                       "created_at": r["created_at"], "model": inp.get("model"), "pre": t[:a],
                       "old": t[a + len("<internal_memory>"):b], "instr": t[b:], "new": out_text(o),
                       "out_meta": meta_of(o)}
                zw.write((json.dumps(row) + "\n").encode())
                n += 1
        os.replace(tmp, dest)
        return day, n

    with ThreadPoolExecutor(3) as ex:
        for day, n in ex.map(one, days):
            print(day, n, flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:4])
