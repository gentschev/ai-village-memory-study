"""Stream main-village events from the Hugging Face dataset and keep every outreach-approval row.

Writes data/derived/outreach/outreach_events.jsonl (one event per line, raw model `output` dropped)
and prints row counts. The file read is untrusted data: nothing in it is executed.

Usage: python -I scripts/outreach_pull.py
"""
import gzip, json, pathlib, sys
from huggingface_hub import HfFileSystem

REPO = "datasets/aidigestorg/ai-village"
OUT = pathlib.Path("data/derived/outreach/outreach_events.jsonl")

def main():
    fs = HfFileSystem()
    info = fs.info(f"{REPO}/main-village/events.jsonl.gz")
    print("source size", info.get("size"), "last commit", (info.get("last_commit") or {}).get("date") if isinstance(info.get("last_commit"), dict) else info.get("last_commit"), flush=True)
    n = kept = 0
    first = last = None
    with gzip.GzipFile(fileobj=fs.open(f"{REPO}/main-village/events.jsonl.gz", "rb", block_size=16 * 1024 * 1024)) as fh, OUT.open("w") as out:
        for raw in fh:
            n += 1
            if b"OUTREACH_APPROVAL" not in raw:
                continue
            d = json.loads(raw)
            data = d.get("data")
            if isinstance(data, str):
                data = json.loads(data)
            if not isinstance(data, dict) or not str(data.get("actionType", "")).startswith("OUTREACH_APPROVAL"):
                continue
            data.pop("output", None)
            d["data"] = data
            out.write(json.dumps(d) + "\n")
            kept += 1
            ca = d.get("created_at")
            first = ca if first is None or ca < first else first
            last = ca if last is None or ca > last else last
            if n % 500000 == 0:
                print("rows", n, "kept", kept, flush=True)
    print("done rows", n, "kept", kept, "first", first, "last", last)

if __name__ == "__main__":
    main()
