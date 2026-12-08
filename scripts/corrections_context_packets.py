# Correction study, full-context check of the next-day tests on days with per-call logs (added 2026-12-06).
# Run from the scratch folder named in S/O below; outputs copied to data/derived/corrections/all/context_calls/.
import json, os, re
S = "scratch/ctx"
O = "scratch/ctxread"
os.chdir(os.path.expanduser("~/ai-village-study"))
U = {u["unit"]: u for u in json.load(open("data/derived/corrections/all/memory_units.json"))}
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
HEAD = open(f"{S}/../ctx/reader_head.md").read() if os.path.exists(f"{S}/reader_head.md") else ""
groups = {"C1": ["M014"], "C2": ["M020", "M023"], "C3": ["M088"], "C4": ["M096", "M097"]}
for g, units in groups.items():
    d = json.load(open(f"{S}/{units[0]}.json"))
    inp = d["input"]
    msgs = inp.get("messages") or inp.get("input") or []
    parts = []
    sysp = inp.get("system")
    if sysp:
        o = []; leaves(sysp, o); parts.append(("SYSTEM", "\n".join(o)))
    for i, m in enumerate(msgs):
        o = []; leaves(m.get("content", m), o)
        parts.append((f"#{i} {m.get('role', m.get('type', '?'))}", "\n".join(o)))
    body = []
    for lab, t in parts:
        t = re.sub(r"<internal_memory>.*?</internal_memory>", "<internal_memory>[MEMORY FILE OMITTED HERE; it was read separately]</internal_memory>", t, flags=re.S)
        body.append(f"===== {lab} =====\n{t}")
    o = []; leaves(d.get("output"), o)
    instr = "\n".join(f"- {U[u]['unit']}: organizer's comment, given {U[u]['decided_at'][:16]} UTC: \"{U[u]['comment'].strip()}\" | in general form: {U[u]['instruction']}" for u in units)
    open(f"{O}/{g}.txt", "w").write(f"AGENT: {U[units[0]]['agent']}\nMODEL CALL AT: {d['created_at'][:19]} UTC\nINSTRUCTION(S):\n{instr}\n\n--- CONTEXT THE AGENT WAS GIVEN (in order) ---\n" + "\n\n".join(body) + "\n\n--- WHAT THE AGENT OUTPUT IN THIS CALL (includes the outreach request) ---\n" + "\n".join(o) + "\n")
    print(g, units, sum(len(t) for _, t in parts), "chars")
