"""Check that every quote in a waiting-rule reading report appears verbatim in the memory version it cites
(added 2026-12-05 for the q3 and q3b readings, whose reports head each version with "## <file>.txt").
Whitespace runs are compared as one space, so a quote that crosses a line break still matches.
Usage: python -I scripts/q3_check_quotes.py <versions_dir> <reading_report.md> [more reports]"""
import pathlib, re, sys

d = pathlib.Path(sys.argv[1])
norm = lambda s: re.sub(r"\s+", " ", s).strip()
tot = [0, 0, 0]
for rep in sys.argv[2:]:
    cur, ok, ws, bad = None, 0, 0, []
    for line in pathlib.Path(rep).read_text().splitlines():
        m = re.match(r"## (\S+\.txt)\b", line)
        if m:
            cur = (d / m.group(1)).read_text(); continue
        if cur is None or not line.startswith("| ") or line.startswith("| Code") or line.startswith("|---"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split(" | ")]
        if len(cells) < 3:
            continue
        q = " | ".join(cells[2:]).replace("\\|", "|")
        if q not in cur and len(q) > 1 and q[0] == q[-1] == '"':
            q = q[1:-1]                       # one November report wrapped each quote in quotation marks
        if q in cur: ok += 1
        elif norm(q) in norm(cur): ws += 1
        else: bad.append(q[:200])
    print(f"{pathlib.Path(rep).name}: exact {ok}, whitespace-only differences {ws}, not found {len(bad)}")
    for b in bad: print("  NOT FOUND:", b)
    tot = [tot[0] + ok, tot[1] + ws, tot[2] + len(bad)]
print(f"total: quotes {sum(tot)}, exact {tot[0]}, whitespace-only differences {tot[1]}, not found {tot[2]}")
