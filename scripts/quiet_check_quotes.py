"""Check every quote in a quiet-turn reading report against the turn it cites.
Usage: python -I scripts/quiet_check_quotes.py <sample_X.md> <reading_X.md>"""
import re, sys
src = open(sys.argv[1]).read()
turns = {int(m.group(1)): m.group(2) for m in re.finditer(r"^## Turn (\d+) \|[^\n]*\n(.*?)(?=^## Turn |\Z)", src, re.S | re.M)}
norm = lambda s: re.sub(r"\s+", " ", s).strip()
ok = ws = 0; bad = []
for line in open(sys.argv[2]):
    if not re.match(r"^\| *\d+ *\|", line):
        continue
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    n, q = int(cells[0]), "|".join(cells[7:]).strip()
    q = q.strip('"').strip("“”").strip()
    if not q or q.lower().startswith("see note"):
        continue
    t = turns.get(n, "")
    if q in t: ok += 1
    elif norm(q) in norm(t): ws += 1
    else: bad.append((n, q[:120]))
print(f"exact {ok}, whitespace-only {ws}, not found {len(bad)}")
for b in bad: print("  NOT FOUND", b)
