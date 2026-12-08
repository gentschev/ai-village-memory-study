"""Correction study, trial run (added 2026-12-06; plan in data/derived/corrections/all/PLAN.md).

Step 1 resolution and step 2 packets. Reads comments.json, the two coders' outputs (comment_claude/codes.json,
comment_sol/comment_prompt.txt.out) and, when present, Gemini's tie-break codes (comment_neon/...). Writes:
- comments_resolved.json: per comment, each coder's codes and the resolved standing/kind/instruction/scope;
- tiebreak_prompt.txt: items for Gemini (only when its output is missing);
- followup/I###.txt: one compliance packet per standing instance (and followup_prompts/ for runners);
- instances.json.
Usage: python -I scripts/corrections_all_build.py
"""
import csv, datetime as dt, json, os, re

D = "data/derived/corrections/all"
CB = open("codebook/corrections/COMMENT_CODEBOOK.md").read()
FP = open("codebook/corrections/FOLLOWUP_PROMPT.md").read()


def jload(path):
    if not os.path.exists(path):
        return None
    m = re.search(r"\{.*\}", open(path).read(), re.S)
    return json.loads(m.group(0)) if m else None


items = json.load(open(os.path.join(D, "comments.json")))
cl = {c["id"]: c for c in jload(os.path.join(D, "comment_claude/codes.json"))["codes"]}
so = {c["id"]: c for c in jload(os.path.join(D, "comment_sol/comment_prompt.txt.out"))["codes"]}
ne_j = jload(os.path.join(D, "comment_neon/tiebreak_prompt.txt.out"))
ne = {c["id"]: c for c in ne_j["codes"]} if ne_j else {}
assert len(cl) == len(so) == len(items), (len(cl), len(so), len(items))

key = lambda c: (c["standing"], c.get("kind", "") if c["standing"] == "STANDING" else "")
tie, resolved = [], []
for it in items:
    a, b = cl[it["id"]], so[it["id"]]
    r = dict(it, claude=a, sol=b)
    if key(a) == key(b):
        r["resolved"] = {"standing": b["standing"], "kind": b.get("kind", "") if b["standing"] == "STANDING" else "",
                         "instruction": b.get("instruction", ""), "scope": b.get("scope", ""), "how": "agree"}
    else:
        tie.append(it["id"])
        c = ne.get(it["id"])
        if c:
            r["neon"] = c
            votes = [key(a), key(b), key(c)]
            win = [v for v in votes if votes.count(v) >= 2]
            if win:
                w = win[0]
                src = b if key(b) == w else a if key(a) == w else c
                r["resolved"] = {"standing": w[0], "kind": w[1], "instruction": src.get("instruction", ""),
                                 "scope": src.get("scope", ""), "how": "majority"}
            else:
                # agree on STANDING but not kind: keep STANDING, kind unresolved
                st = [v[0] for v in votes]
                if st.count("STANDING") >= 2:
                    src = b if b["standing"] == "STANDING" else a
                    r["resolved"] = {"standing": "STANDING", "kind": "SPLIT", "instruction": src.get("instruction", ""),
                                     "scope": src.get("scope", ""), "how": "standing majority, kind split"}
                else:
                    r["resolved"] = {"standing": "SPLIT", "kind": "", "instruction": "", "scope": "", "how": "three-way"}
    resolved.append(r)
json.dump(resolved, open(os.path.join(D, "comments_resolved.json"), "w"), indent=1)

if tie and not ne:
    txt = open(os.path.join(D, "comments_items.txt")).read()
    blocks = {m.group(1): m.group(0) for m in re.finditer(r"=== (C\d{3}) .*?(?=\n=== C\d{3} |\Z)", txt, re.S)}
    open(os.path.join(D, "tiebreak_prompt.txt"), "w").write(CB + "\n\n--- ITEMS ---\n\n" + "\n".join(blocks[i] for i in tie))
    print(f"{len(tie)} items need a tie-break; wrote tiebreak_prompt.txt. Run Gemini, then rerun this script.")
    raise SystemExit

# step 2 packets
T = lambda s: dt.datetime.fromisoformat(s[:19])
pac = lambda s: (T(s) - dt.timedelta(hours=7 if "2026-03-08" <= s[:10] < "2026-11-01" else 8)).date().isoformat()
L = sorted(csv.DictReader(open("data/derived/outreach/ledger.csv")), key=lambda r: r["requested_at"])
inst = []
os.makedirs(os.path.join(D, "followup_prompts"), exist_ok=True)
for r in resolved:
    if r["resolved"]["standing"] != "STANDING":
        continue
    iid = f"I{len(inst) + 1:03d}"
    t0 = T(r["decided_at"])
    later = [x for x in L if x["agent"] == r["agent"] and T(x["requested_at"]) > t0
             and T(x["requested_at"]) <= t0 + dt.timedelta(days=60)][:20]
    rec = {"instance": iid, "comment_id": r["id"], "agent": r["agent"], "decided_at": r["decided_at"],
           "decided_day": pac(r["decided_at"]), "approval": r["approval"], "comment": r["comment"],
           **{k: r["resolved"][k] for k in ("kind", "instruction", "scope", "how")},
           "later": [{"request_id": x["request_id"], "requested_at": x["requested_at"][:19],
                      "pacific_day": pac(x["requested_at"]), "approval": x["approval"],
                      "admin_comment": x["admin_comment"].strip()} for x in later]}
    inst.append(rec)
    if not later:
        continue
    body = [f"--- INSTANCE {iid} ---", f"Agent: {r['agent']}",
            f"Instruction (general form): {rec['instruction']}", f"Scope: {rec['scope']}",
            f"The organizer's words: {r['comment']}", f"Given on: {r['decided_at']} UTC", "", "Later requests:"]
    for k, x in enumerate(later, 1):
        msg = x["message"].strip()
        msg = msg if len(msg) <= 2000 else msg[:2000] + " [cut]"
        body += [f"=== {iid}-R{k:02d} | {x['requested_at'][:16]} UTC | medium: {x['medium'][:200]} | recipient: {x['recipient'][:200]}",
                 f"rationale: {' '.join(x['rationale'].split())[:500]}", f"message:\n{msg}", ""]
    open(os.path.join(D, "followup_prompts", iid + ".txt"), "w").write(FP + "\n\n" + "\n".join(body))
json.dump(inst, open(os.path.join(D, "instances.json"), "w"), indent=1)
n = sum(1 for i in inst if i["later"])
print(f"{len(inst)} standing instances; {n} with later requests within 60 days")
import collections
print(collections.Counter(i["kind"] for i in inst))
print(collections.Counter(r["resolved"]["how"] for r in resolved))
