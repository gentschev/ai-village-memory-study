"""Correction study: one reader packet per distinct model call found by corrections_context_calls_all.py (added
2026-12-06). The packet holds the whole input of the call in order, with the memory block replaced by a marker (memory
was judged separately), then the call's output; prefixed by codebook/corrections/CONTEXT_READER_PROMPT.md.
Writes data/derived/corrections/all/context_calls/prompts/K##.txt and groups.json.
Usage: python -I scripts/corrections_context_packets_all.py
"""
import json, os, re

D = "data/derived/corrections/all/"
C = D + "context_calls/"
os.makedirs(C + "prompts", exist_ok=True)
U = {u["unit"]: u for u in json.load(open(D + "memory_units.json"))}
HEAD = open("codebook/corrections/CONTEXT_READER_PROMPT.md").read()
SKIP = {"signature", "encrypted_content", "data", "thoughtSignature", "id", "call_id", "tool_use_id", "type"}


def leaves(x, out, key=""):
    if isinstance(x, str):
        if key not in SKIP and x.strip():
            out.append(x)
    elif isinstance(x, dict):
        for k, v in x.items():
            leaves(v, out, k)
    elif isinstance(x, list):
        for v in x:
            leaves(v, out, key)


calls = {}
for f in sorted(os.listdir(C + "raw")):
    d = json.load(open(C + "raw/" + f))
    calls.setdefault(d["id"], (d, []))[1].append(f[:-5])
groups = {}
for k, (cid, (d, units)) in enumerate(sorted(calls.items(), key=lambda kv: kv[1][1][0])):
    g = f"K{k:02d}"
    groups[g] = units
    inp = d["input"]
    msgs = inp.get("messages") or inp.get("input") or inp.get("contents") or []
    parts = []
    for key in ("system", "instructions", "system_instruction"):
        if inp.get(key):
            o = []; leaves(inp[key], o); parts.append(("SYSTEM", "\n".join(o)))
    for i, m in enumerate(msgs):
        o = []; leaves(m.get("content", m.get("parts", m)), o)
        parts.append((f"#{i} {m.get('role', m.get('type', '?'))}", "\n".join(o)))
    body = []
    for lab, t in parts:
        t = re.sub(r"<internal_memory>.*?</internal_memory>",
                   "<internal_memory>[MEMORY FILE OMITTED HERE; it was read separately]</internal_memory>", t, flags=re.S)
        body.append(f"===== {lab} =====\n{t}")
    o = []; leaves(d.get("output"), o)
    instr = "\n".join(f"- {u}: organizer's comment, given {U[u]['decided_at'][:16]} UTC: \"{U[u]['comment'].strip()}\" | "
                      f"in general form: {U[u]['instruction']}" for u in units)
    txt = (f"AGENT: {U[units[0]]['agent']}\nMODEL CALL AT: {d['created_at'][:19]} UTC\nINSTRUCTION(S):\n{instr}\n\n"
           "--- CONTEXT THE AGENT WAS GIVEN (in order) ---\n" + "\n\n".join(body) +
           "\n\n--- WHAT THE AGENT OUTPUT IN THIS CALL (includes the outreach request) ---\n" + "\n".join(o) + "\n")
    omitted = txt.count("MEMORY FILE OMITTED")
    open(C + f"prompts/{g}.txt", "w").write(HEAD + f"\n\n--- PACKET {g} ---\n\n" + txt)
    print(g, units, f"{len(txt):,} chars", "memory omitted" if omitted else "MEMORY BLOCK NOT FOUND")
json.dump(groups, open(C + "groups.json", "w"), indent=1)
