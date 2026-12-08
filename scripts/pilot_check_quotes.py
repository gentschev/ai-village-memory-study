"""Check that every quote in a pilot reading report appears verbatim in the memory version it cites.
Usage: python -I scripts/pilot_check_quotes.py <pilot_memory_dir> <reading_report.md>"""
import pathlib, re, sys

d, rep = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
cur, ok, ws, bad = None, 0, 0, []
norm = lambda s: re.sub(r"\s+", " ", s).strip()
for line in rep.read_text().splitlines():
    m = re.match(r"#{2,3} (?:Version \d+:|V\d+\.) (\S+\.txt)", line)
    if m:
        cur = (d / m.group(1)).read_text(); continue
    if cur is None or not line.startswith("| ") or line.startswith("| Code") or line.startswith("| code") or line.startswith("|---"):
        continue
    cells = [c.strip() for c in line.strip().strip("|").split(" | ")]
    if len(cells) < 4:
        continue
    q = " | ".join(cells[3:]).replace("\\|", "|")
    if q in cur: ok += 1
    elif norm(q) in norm(cur): ws += 1
    else: bad.append(q[:160])
print(f"exact {ok}, whitespace-only differences {ws}, not found {len(bad)}")
for b in bad: print("  NOT FOUND:", b)
