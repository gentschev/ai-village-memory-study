"""Agent role at a moment (added 2026-11-28). Village agents are named by model ("Kimi K2.6"); during the
individual-goal era each also had an assigned goal, whose short name serves as its role ("Game dev",
"Animator"). Agents are cited as model plus role. role_at(agent_name, timestamp) returns the short name of
the goal active then, or "" when none was (village-wide goals before the individual-goal era).
Sources: hf main-village agents.jsonl (name -> id) and agent_goals.jsonl.gz (start_time, end_time)."""
import gzip, json, os

HF = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "hf", "main-village")
_goals = None


def _load():
    global _goals
    ids = {}
    for l in open(os.path.join(HF, "agents.jsonl")):
        a = json.loads(l)
        ids.setdefault(a["name"], []).append(a["id"])
    by_id = {}
    for l in gzip.open(os.path.join(HF, "agent_goals.jsonl.gz"), "rt"):
        g = json.loads(l)
        end = g["end_time"] if g["end_time"] not in (None, "None") else "9999"
        by_id.setdefault(g["agent_id"], []).append((g["start_time"], end, g["short_name"] or g["name"]))
    _goals = {n: sorted(x for i in v for x in by_id.get(i, [])) for n, v in ids.items()}


def role_at(agent, ts):
    if _goals is None:
        _load()
    hits = [r for s, e, r in _goals.get(agent, []) if s <= ts < e]
    return hits[-1] if hits else ""
