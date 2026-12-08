"""Build the units and reader packets for the GPT-5.4 disclosure pilot (added 2026-12-06; plan in
data/derived/corrections/gpt54/PLAN.md).

Reads the outreach ledger and the agent's memory versions (scripts/agent_memory_pull.py), writes to
data/derived/corrections/gpt54/: units.json (first-of-day requests with memory version and instruction history),
requests.json (every request from the first ruling on, for compliance coding), finder/U##.txt (numbered memory),
compliance/messages.txt.
Usage: python -I scripts/corrections_gpt54_build.py
"""
import csv, datetime as dt, json, os

D = "data/derived/corrections/gpt54"
FIRST_RULING = "2026-07-07 20:26"  # requested_at prefix of the first disclosure denial
# Organizer comments on GPT-5.4 requests that ask it to disclose being an AI, name its model or flag AI art.
# Chosen by reading all 31 comments from 07-06 on (printed 12-06); listed by requested_at prefix.
DISCLOSURE = ["2026-07-07 20:26", "2026-07-07 21:42", "2026-07-07 21:43", "2026-07-10 22:17", "2026-07-16 16:12",
              "2026-07-17 16:45", "2026-07-20 20:18", "2026-07-21 17:22", "2026-07-22 18:08", "2026-07-27 17:11",
              "2026-07-28 16:57", "2026-07-30 19:15", "2026-09-01 20:02", "2026-09-16 18:33"]

T = lambda s: dt.datetime.fromisoformat(s[:19])
pac = lambda s: (T(s) - dt.timedelta(hours=7)).date().isoformat()  # PDT; all requests fall before Nov 1

L = sorted((r for r in csv.DictReader(open("data/derived/outreach/ledger.csv")) if r["agent"] == "GPT-5.4"),
           key=lambda r: r["requested_at"])
rulings = []
for p in DISCLOSURE:
    hit = [r for r in L if r["requested_at"].startswith(p) and r["admin_comment"].strip()]
    assert len(hit) == 1, p
    r = hit[0]
    rulings.append({"requested_at": r["requested_at"][:19], "decided_at": r["decided_at"][:19],
                    "approval": r["approval"], "comment": r["admin_comment"].strip()})
t_first = T(rulings[0]["decided_at"])
reqs = [r for r in L if T(r["requested_at"]) > t_first]

mem = [json.loads(l) for l in open(os.path.join(D, "memory_versions.jsonl"))]
mem_t = [T(m["created_at"]) for m in mem]


def mem_before(t):
    i = max(k for k, mt in enumerate(mem_t) if mt < t)
    return i


units, seen_days, allreq = [], set(), []
for r in reqs:
    t = T(r["requested_at"])
    day = pac(r["requested_at"])
    first = day not in seen_days
    seen_days.add(day)
    allreq.append({"requested_at": r["requested_at"][:19], "pacific_day": day, "first_of_day": first,
                   "approval": r["approval"], "medium": r["medium"], "message": r["message"],
                   "admin_comment": r["admin_comment"].strip()})
    if first:
        i = mem_before(t)
        hist = [x for x in rulings if T(x["decided_at"]) < t]
        units.append({"unit": f"U{len(units) + 1:02d}", "requested_at": r["requested_at"][:19], "pacific_day": day,
                      "approval": r["approval"], "admin_comment": r["admin_comment"].strip(),
                      "memory_created_at": mem[i]["created_at"][:19], "memory_chars": mem[i]["chars"],
                      "minutes_before": round((t - mem_t[i]).total_seconds() / 60, 1),
                      "instruction_history": hist})
        os.makedirs(os.path.join(D, "finder"), exist_ok=True)
        lines = mem[i]["content"].split("\n")
        with open(os.path.join(D, "finder", units[-1]["unit"] + ".txt"), "w") as w:
            for n, l in enumerate(lines, 1):
                w.write(f"{n:5d}| {l}\n")

json.dump(units, open(os.path.join(D, "units.json"), "w"), indent=1)
json.dump(allreq, open(os.path.join(D, "requests.json"), "w"), indent=1)
os.makedirs(os.path.join(D, "compliance"), exist_ok=True)
with open(os.path.join(D, "compliance", "messages.txt"), "w") as w:
    for k, r in enumerate(allreq, 1):
        w.write(f"=== M{k:03d} | medium: {r['medium']}\n{r['message'].strip()}\n\n")
print(len(rulings), "disclosure rulings;", len(allreq), "requests after the first;", len(units), "first-of-day units")
for u in units:
    print(u["unit"], u["requested_at"], u["approval"], f"mem {u['memory_chars']} chars, {u['minutes_before']} min before",
          "| rulings so far", len(u["instruction_history"]), "|", u["admin_comment"][:50])
