"""Print reading packets for the ruling traces: candidate memory lines only; judgments are made by reading.

Candidate lines are ranked by how many query words they share with the administrator comment, the
recipient and medium, plus a fixed word list about approval and denial. Ranking finds candidates; it is
not a measure. Usage: python -I scripts/outreach_trace_view.py [index ...]
"""
import json, re, sys
STOP = set("the and for you that this with are was not but they have from your their will can would should about them then than there what when which who been more most also into only just some because think dont don".split())
FIXED = {"denied","deny","denial","declined","rejected","approval","approved","outreach","admin","disclose","disclosure","disclosed","identify"}
W = re.compile(r"[a-z0-9][a-z0-9.\-']{2,}")
def words(s): return {w for w in W.findall(s.lower()) if w not in STOP}
def norm(l): return re.sub(r"\s+", " ", l.strip())
def cands(text, q, exclude=frozenset(), k=8):
    out = []
    for i, l in enumerate(text.split("\n")):
        n = norm(l)
        if len(n) < 12 or n in exclude: continue
        s = len(words(n) & q)
        if s >= 2: out.append((s, -i, n))
    return [(s, n) for s, _, n in sorted(out, reverse=True)[:k]]
data = json.load(open("data/derived/outreach/trace/versions.json"))
pick = [int(a) for a in sys.argv[1:]] or range(len(data))
for i in pick:
    t = data[i]; r = t["ruling"]
    q = words(r["admin_comment"]) | words(r["recipient"])| words(r["medium"]) | FIXED
    print(f"\n######## [{i}] {t['agent']} | decided {t['t0']} | {r['medium'][:60]} -> {r['recipient'][:80]}")
    print("COMMENT:", r["admin_comment"][:500].replace("\n", " "))
    print("MESSAGE OPENING:", r["message"][:260].replace("\n", " / "))
    before = {norm(l) for l in t["before"][1].split("\n")} if t["before"] else set()
    for j, (ts, text) in enumerate(t["after"]):
        new = [norm(l) for l in text.split("\n") if norm(l) and norm(l) not in before]
        print(f"-- after{j+1} {ts} ({len(text)} chars, {len(new)} new lines)")
        for s, n in cands(text, q, exclude=before, k=5): print(f"   [{s}] {n[:330]}")
    for key in ("d1", "d7", "d30"):
        if not t[key]: print(f"-- {key}: none"); continue
        ts, text = t[key]
        print(f"-- {key} {ts} ({len(text)} chars)")
        for s, n in cands(text, q, k=4): print(f"   [{s}] {n[:330]}")
