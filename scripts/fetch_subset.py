"""Stream the gated Hugging Face tables and keep only the rows for chosen agents and dates.

Nothing is stored except the filtered rows, so disk use is the subset, not the 280 GB. Each
table is still read once over the network (the big ones: computer_use_turns 4.0 GB,
agent_memories 3.2 GB, events 0.5 GB gzipped for the main village).

Needs: access approved on huggingface.co/datasets/aidigestorg/ai-village, and a read token in
HF_TOKEN (or `hf auth login`). Written before approval, so untested against the real files;
field names follow the dataset card and the public feed and may need a fix against SCHEMA.md.

Usage:
  python -I scripts/fetch_subset.py --village main-village --since 2026-07-06 \
      --agents "DeepSeek-V4-Pro" "Grok 4.5" "Claude Opus 4.6" "GPT-5.6 Sol"
  python -I scripts/fetch_subset.py --village main-village --list-agents
"""
import argparse, gzip, json, os, pathlib, sys

try:
    from huggingface_hub import HfFileSystem
except ImportError:
    sys.exit("pip install huggingface_hub (see requirements.txt)")

REPO = "datasets/aidigestorg/ai-village"
TABLES = {
    # table: (agent id field candidates, timestamp field, session field candidates)
    "computer_use_sessions": (["agent_id", "agentId"], "created_at", []),
    "computer_use_turns": ([], "created_at", ["session_id", "sessionId", "computer_use_session_id"]),
    "chat_messages": (["agent_speaker_id", "agentSpeakerId", "speaker_id"], "created_at", []),
    "events": (["agent_id", "agentId", "speaker_id", "speakerId"], "created_at", []),
    "agent_memories": (["agent_id", "agentId"], "created_at", []),
    "claude_code_sessions": (["agent_id", "agentId"], "created_at", []),
    "claude_code_messages": ([], "created_at", ["session_id", "sessionId", "claude_code_session_id"]),
}


def open_table(fs, village, table):
    path = f"{REPO}/{village}/{table}.jsonl.gz"
    return gzip.GzipFile(fileobj=fs.open(path, "rb"))


def rows(fh):
    for line in fh:
        line = line.strip()
        if line:
            yield json.loads(line)


def first(d, keys):
    for k in keys:
        if k in d and d[k] is not None:
            return d[k]
    # events keep the agent inside a data blob
    data = d.get("data") or {}
    for k in keys:
        if k in data and data[k] is not None:
            return data[k]
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--village", default="main-village")
    ap.add_argument("--agents", nargs="*", default=[], help="agent display names, exactly as in agents.jsonl.gz")
    ap.add_argument("--since", default=None, help="ISO date; rows before it are dropped")
    ap.add_argument("--until", default=None)
    ap.add_argument("--tables", nargs="*", default=list(TABLES))
    ap.add_argument("--out", default="data/hf")
    ap.add_argument("--agent-ids", nargs="*", default=[], help="agent ids, used in addition to --agents")
    ap.add_argument("--all-agents-tables", nargs="*", default=[],
                    help="tables kept for every agent, not just the chosen ones (e.g. chat_messages)")
    ap.add_argument("--no-window-tables", nargs="*", default=[],
                    help="tables kept over all dates for the chosen agents (e.g. agent_memories)")
    ap.add_argument("--list-agents", action="store_true")
    a = ap.parse_args()

    fs = HfFileSystem(token=os.environ.get("HF_TOKEN"))
    out = pathlib.Path(a.out) / a.village
    out.mkdir(parents=True, exist_ok=True)

    agents = list(rows(open_table(fs, a.village, "agents")))
    (out / "agents.jsonl").write_text("\n".join(json.dumps(x) for x in agents) + "\n")
    if a.list_agents or not (a.agents or a.agent_ids):
        for x in agents:
            print(x.get("id"), "|", x.get("name"), "|", x.get("model_string") or x.get("modelString"))
        if not (a.agents or a.agent_ids):
            return
    by_name = {x.get("name"): x.get("id") for x in agents}
    missing = [n for n in a.agents if n not in by_name]
    if missing:
        sys.exit(f"unknown agent names: {missing}")
    known_ids = {x.get("id") for x in agents}
    bad = [i for i in a.agent_ids if i not in known_ids]
    if bad:
        sys.exit(f"unknown agent ids: {bad}")
    keep_ids = {by_name[n] for n in a.agents} | set(a.agent_ids)

    def in_window(r, tsfield, table):
        if table in a.no_window_tables:
            return True
        ts = r.get(tsfield) or r.get("createdAt") or ""
        if a.since and ts[:10] < a.since:
            return False
        if a.until and ts[:10] > a.until:
            return False
        return True

    # sessions first: turns are filtered by session id
    keep_sessions = set()
    for table in a.tables:
        idfields, tsfield, sessfields = TABLES[table]
        n_in = n_out = 0
        with open_table(fs, a.village, table) as fh, open(out / f"{table}.jsonl", "w") as w:
            for r in rows(fh):
                n_in += 1
                if not in_window(r, tsfield, table):
                    continue
                if table in a.all_agents_tables:
                    pass
                elif idfields:
                    aid = first(r, idfields)
                    if aid not in keep_ids:
                        continue
                elif sessfields:
                    sid = first(r, sessfields)
                    if sid not in keep_sessions:
                        continue
                if table.endswith("_sessions"):
                    keep_sessions.add(r.get("id"))
                w.write(json.dumps(r) + "\n")
                n_out += 1
        print(f"{table}: kept {n_out:,} of {n_in:,}", flush=True)
    print("done ->", out)


if __name__ == "__main__":
    main()
