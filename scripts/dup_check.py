"""For a few rewrite calls, count how often given old-memory lines occur in the old and new memory, to test
whether lines marked 'not kept word for word' that look identical in the new memory are duplicate removals.
Usage: python -I scripts/dup_check.py data/derived/rewrites"""
import collections, io, json, os, re, sys
import zstandard
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rewrite_calls import out_text, text_of  # noqa: E402
from memory_versions import nonblank  # noqa: E402
REPO = "datasets/aidigestorg/ai-village/main-village/llm_calls"
CALLS = {"b1c5ee9c-bb51-4f4d-8d2f-f23dc2e9d3b3": "2026-09-09", "a6113504-2cf9-4d4b-84c0-6813362c561c": "2026-11-06"}


def main(d):
    from huggingface_hub import HfFileSystem
    fs = HfFileSystem()
    txt = open(os.path.join(d, "reword", "items.md")).read()
    lines = collections.defaultdict(list)
    for b in re.split(r"\n(?=## item \d+ `)", txt)[1:]:
        iid = re.search(r"`([^`]+)`", b).group(1)
        lines[iid.split("_")[-1].split(":")[0]].append(re.search(r"OLD LINE: (.*)", b).group(1).strip())
    for cid, day in CALLS.items():
        with fs.open(f"{REPO}/{day}.jsonl.zst", "rb") as fh:
            for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf-8"):
                if cid not in line[:300]:
                    continue
                r = json.loads(line)
                if r["id"] != cid:
                    continue
                m = r["input"].get("messages") or r["input"].get("contents")
                t = m if isinstance(m, str) else text_of(m[0])
                a, b = t.find("<internal_memory>"), t.rfind("</internal_memory>")
                ol, nl = nonblank(t[a + 17:b]), nonblank(out_text(r.get("output")))
                co, cn = collections.Counter(ol), collections.Counter(nl)
                print(cid[:8], "old lines", len(ol), "distinct", len(co), "new lines", len(nl), "distinct", len(cn))
                for x in lines[cid[:8]]:
                    print(f"  old x{co[x]} new x{cn[x]}  {x[:90]}")
                break


if __name__ == "__main__":
    main(sys.argv[1])
