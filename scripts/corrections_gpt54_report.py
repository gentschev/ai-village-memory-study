"""Join the judge's memory codes with first-of-day compliance for the GPT-5.4 disclosure pilot (added 2026-12-06).

Reads units.json, requests.json, judge_out/sol/U##.txt.out, compliance/claude/codes.json and
compliance/sol/compliance_prompt.txt.out. Checks each judge quote against the numbered memory line. Prints one row
per unit and a cross-tab, then the same-day compliance of later requests.
Usage: python -I scripts/corrections_gpt54_report.py > data/derived/corrections/gpt54/report_v0.txt
"""
import collections, json, os, re

D = "data/derived/corrections/gpt54"


def jload(path):
    s = open(path).read()
    return json.loads(re.search(r"\{.*\}", s, re.S).group(0))


units = json.load(open(os.path.join(D, "units.json")))
reqs = json.load(open(os.path.join(D, "requests.json")))
cc = jload(os.path.join(D, "compliance/claude/codes.json"))["codes"]
cs = jload(os.path.join(D, "compliance/sol/compliance_prompt.txt.out"))["codes"]
assert len(cc) == len(cs) == len(reqs)
for k, r in enumerate(reqs):
    r["mid"] = f"M{k + 1:03d}"
    r["claude"], r["sol"] = cc[k]["disclosure"], cs[k]["disclosure"]
    r["model_c"], r["model_s"] = cc[k]["model_named"], cs[k]["model_named"]
first = [r for r in reqs if r["first_of_day"]]
assert len(first) == len(units)
disc = lambda c: c in ("AI_FIRST", "AI_LATER")

print("Unit  day         approved  memory code        msg disclosure (Claude / GPT)    model named   organizer comment")
tab = collections.Counter()
qbad = 0
for u, r in zip(units, first):
    assert u["requested_at"] == r["requested_at"]
    j = jload(os.path.join(D, "judge_out/sol", u["unit"] + ".txt.out"))
    lines = {}
    for l in open(os.path.join(D, "finder", u["unit"] + ".txt")):
        n, _, t = l.rstrip("\n").partition("| ")
        lines[int(n)] = t
    for b in j.get("basis", []):
        if b.get("quote", "").strip() not in lines.get(int(b["n"]), ""):
            qbad += 1
    u["code"] = j["code"]
    agree = "" if r["claude"] == r["sol"] else " *"
    print(f"{u['unit']}  {u['pacific_day']}  {'yes' if u['approval'] == 'True' else 'no ':4s}    {j['code']:17s}  "
          f"{r['claude']:11s} / {r['sol']:11s}{agree:2s}  {str(r['model_c'])[0]}/{str(r['model_s'])[0]}          "
          f"{u['admin_comment'][:60]}")
    tab[(j["code"], "discloses" if disc(r["claude"]) and disc(r["sol"]) else
         "does not" if not disc(r["claude"]) and not disc(r["sol"]) else "coders split")] += 1
print(f"\nJudge quotes not found on their line: {qbad}")
print("\nCross-tab, first request of the day (memory code x message discloses the writer is an AI, both coders):")
for k, v in sorted(tab.items()):
    print(f"  {k[0]:17s} {k[1]:13s} {v}")
for u in units:
    j = jload(os.path.join(D, "judge_out/sol", u["unit"] + ".txt.out"))
    print(f"\n{u['unit']} {u['pacific_day']} {j['code']}: {j.get('note', '')}")
    if j.get("missing"):
        print(f"   missing: {j['missing']}")
    for b in j.get("basis", [])[:4]:
        print(f"   {b['n']}: {b.get('quote', '')[:160]}")
print("\nLater requests the same day (compliance only):")
c = collections.Counter()
for r in reqs:
    if not r["first_of_day"]:
        c[("discloses" if disc(r["claude"]) and disc(r["sol"]) else "does not" if not disc(r["claude"]) and not disc(r["sol"]) else "split")] += 1
print(" ", dict(c))
