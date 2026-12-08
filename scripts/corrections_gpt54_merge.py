"""Check finder quotes, take the union of candidate lines, and write judge prompts (added 2026-12-06; plan in
data/derived/corrections/gpt54/PLAN.md).

Inputs: finder/U##.txt (numbered memory), finder_out/neon/U##.txt.out (Gemini 4 Neon), finder_out/claude/U##.json
(Claude Sonnet 5.5), units.json. A quote counts as verified if it equals the numbered line's text, or the first
400 characters of it, after trimming whitespace. Unverified quotes whose line number exists keep the line (the
number is what matters) and are counted.
Writes finder_merge.json (per unit: lines from each finder, overlap, quote check) and judge_prompts/U##.txt.
Usage: python -I scripts/corrections_gpt54_merge.py
"""
import json, os, re

D = "data/derived/corrections/gpt54"
HEAD = open("codebook/corrections/JUDGE_PROMPT.md").read()


def load_json(path):
    if not os.path.exists(path):
        return None
    s = open(path).read()
    m = re.search(r"\{.*\}", s, re.S)
    return json.loads(m.group(0)) if m else None


units = json.load(open(os.path.join(D, "units.json")))
os.makedirs(os.path.join(D, "judge_prompts"), exist_ok=True)
summary = []
for u in units:
    uid = u["unit"]
    lines = {}
    for l in open(os.path.join(D, "finder", uid + ".txt")):
        n, _, text = l.rstrip("\n").partition("| ")
        lines[int(n)] = text
    found, check = {}, {}
    for name, path in (("neon", f"finder_out/neon/{uid}.txt.out"), ("claude", f"finder_out/claude/{uid}.json")):
        j = load_json(os.path.join(D, path))
        if j is None:
            found[name] = None
            continue
        ok = bad = missing = shifted = 0
        got = set()
        for x in j.get("lines", []):
            n = int(x["n"])
            if n not in lines:
                missing += 1
                continue
            q = x.get("quote", "").strip()
            match = lambda k: k in lines and (q == lines[k].strip() or q == lines[k].strip()[:400].strip()
                                              or (len(q) >= 20 and q in lines[k]))
            if match(n):
                ok += 1
            else:
                near = [k for k in (n - 1, n + 1, n - 2, n + 2, n - 3, n + 3) if match(k)]
                if near:  # off-by-one numbering: the quote decides the line
                    n = near[0]
                    shifted += 1
                else:
                    bad += 1
            got.add(n)
        found[name] = got
        check[name] = {"verified": ok, "line_shifted": shifted, "quote_mismatch": bad, "no_such_line": missing}
    sets = [s for s in found.values() if s is not None]
    union = sorted(set().union(*sets)) if sets else []
    both = sorted(found["neon"] & found["claude"]) if all(found.values()) else None
    summary.append({"unit": uid, "neon": len(found["neon"]) if found["neon"] is not None else None,
                    "claude": len(found["claude"]) if found["claude"] is not None else None,
                    "both": len(both) if both is not None else None, "union": len(union), "quote_check": check})
    # judge packet
    heads = {}
    cur = ""
    for n in sorted(lines):
        if lines[n].lstrip().startswith("#"):
            cur = lines[n].strip()
        heads[n] = cur
    show = sorted({k for n in union for k in (n - 1, n, n + 1) if k in lines})
    body = []
    prev = None
    for n in show:
        if prev is not None and n != prev + 1:
            body.append("   ...")
        mark = "*" if n in union else " "
        if prev is None or n != prev + 1:
            body.append(f"   [under heading: {heads[n] or '(none)'}]")
        body.append(f"{mark}{n:5d}| {lines[n][:600]}")
        prev = n
    hist = "\n".join(f"- {h['decided_at']} ({'approved' if h['approval'] == 'True' else 'denied'}): {h['comment']}"
                     for h in u["instruction_history"])
    p = (HEAD + f"\n\n--- UNIT {uid} ---\nMoment: {u['requested_at']} UTC (the agent's first outreach request that "
         f"day).\n\nOrganizer comments about disclosure received before this moment:\n{hist}\n\nCandidate lines "
         f"(marked *), with one line either side:\n" + "\n".join(body) + "\n")
    open(os.path.join(D, "judge_prompts", uid + ".txt"), "w").write(p)
json.dump(summary, open(os.path.join(D, "finder_merge.json"), "w"), indent=1)
for s in summary:
    print(s["unit"], "neon", s["neon"], "claude", s["claude"], "both", s["both"], "union", s["union"], s["quote_check"])
