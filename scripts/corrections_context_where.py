# Correction study, full-context check of the next-day tests on days with per-call logs (added 2026-12-06).
# Run from the scratch folder named in S/O below; outputs copied to data/derived/corrections/all/context_calls/.
import json, os, re, csv
os.chdir(os.path.expanduser("~/ai-village-study"))
S = "scratch/ctx"
U = {u["unit"]: u for u in json.load(open("data/derived/corrections/all/memory_units.json"))}
def strings(x, path=""):
    if isinstance(x, str):
        yield path, x
    elif isinstance(x, dict):
        for k, v in x.items():
            yield from strings(v, path + "." + k)
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from strings(v, f"{path}[{i}]")
norm = lambda s: " ".join(s.split()).lower()
for k in ["M014", "M020", "M023", "M088", "M096", "M097"]:
    d = json.load(open(f"{S}/{k}.json")); u = U[k]
    ss = list(strings(d["input"]))
    total = sum(len(s) for _, s in ss)
    snip = norm(u["comment"])[:45]
    print(f"=== {k} {u['agent']} decided {u['decided_at'][:16]} call {d['created_at'][:16]}; context {total:,} chars in {len(ss)} strings")
    hits = [(p, s) for p, s in ss if snip in norm(s)]
    for p, s in hits:
        i = norm(s).find(snip); ctx = norm(s)[max(0, i - 250): i + 120]
        print(f"  COMMENT FOUND at {p} (string {len(s):,} chars): ...{ctx}...")
    if not hits:
        print("  comment text not in context")
    # memory location and outreach responses visible
    mem = [p for p, s in ss if "<internal_memory>" in s or "internal memory is always present" in s.lower()]
    print("  memory in:", mem[:2])
    resp = [(p, s) for p, s in ss if "OUTREACH_APPROVAL_RESPONSE" in s]
    n = sum(s.count("OUTREACH_APPROVAL_RESPONSE") for _, s in resp)
    print(f"  outreach responses visible in chat events: {n}, in {[p for p,_ in resp][:6]}")
    first_chat = [s for p, s in ss if "has happened since" in s][:1]
    if first_chat:
        ts = re.findall(r'"timestamp": "([^"]+)"', first_chat[0]) or re.findall(r'(\d{4}-\d\d-\d\d[ T]\d\d:\d\d)', first_chat[0])
        print("  first chat block:", len(first_chat[0]), "chars; timestamps", ts[:1], ts[-1:])
    json.dump([[p, s] for p, s in ss], open(f"{S}/{k}_strings.json", "w"))
