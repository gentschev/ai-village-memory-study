"""Script stage on every line and the probability draws of SAMPLE_PLAN_v4 (added 2026-11-29).

Population: accepted rewrite calls (gate0/calls.csv, accepted == 1) of all 48 agents (the four November joiners
only have period C calls; estimates are reported with and without them). Lines: sectioned non-blank old lines
(eval_fetch.sectioned).

Script stage per line (reader_packets.script_stage, plus the v4 routing rules): lines under 25 characters and
lines whose text occurs under more than one section of the old memory go to the reader pool (R); otherwise
K1 word for word, K3 duplicate removed, K2 format only, X1 separator; anything else R.

Draws (seed 20261129), each with stored inclusion probabilities:
- breadth: per agent-period cell, floor 14 lines (28 for the named oversampled agents) plus a share of the
  rest of 2,200 in proportion to the cell's R lines; rewrites by systematic PPS on R-line count (certainty
  units taken first), one R line per selected rewrite (more only when the cell has fewer rewrites than lines).
  Within a cell every R line then has probability n / R_cell (self-weighting).
- screen: per period, 2,333 R lines and 1,000 script-resolved lines (K1, K2, K3), equal probability within
  period and pool (two-stage: rewrite with probability proportional to its count, then a line; drawn with
  replacement, duplicates dropped; inclusion probability recorded as n / N).
- audit: K1 60 random plus 40 from the risk stratum (lines under 60 characters, table rows, or K1 lines whose
  first new copy sits under a different section heading), K2 25, K3 25; equal probability within stratum.

Outputs under <d>/sample/: call_counts.csv (script-stage counts per accepted call: the exact census),
cells.csv, lines.jsonl (every drawn line: id, component, call_id, pos, agent, period, cell, code, p, text,
section, before, after), summary.txt.
Usage: python -I scripts/sample_build.py data/derived/rewrites"""
import collections, csv, glob, io, json, math, os, random, sys
import zstandard
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from memory_versions import nonblank  # noqa: E402
from eval_fetch import sectioned  # noqa: E402
from reader_packets import script_stage, SEP  # noqa: E402
from format_norm import norm  # noqa: E402

OVERSAMPLE = {"Kimi K2.6", "Gemini 3.5 Flash", "Claude Haiku 4.5", "GPT-6 Sol", "GPT-5.5", "Claude Opus 4.7",
              "Claude Fable 5.1"}
BREADTH, FLOOR, SCREEN_R, SCREEN_S = 2200, 14, 2333, 1000
SEED = 20261129


def texts(d):
    for f in sorted(glob.glob(os.path.join(d, "texts", "*.jsonl.zst"))):
        with open(f, "rb") as fh:
            for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf-8"):
                yield json.loads(line)


def codes(old_text, new_text):
    old = sectioned(nonblank(old_text))
    newl = nonblank(new_text)
    new = sectioned(newl)
    secs = collections.defaultdict(set)
    for _, t, s, _h in old:
        secs[t].add(s)
    # same result as reader_packets.script_stage, in linear time
    ncount = collections.Counter(x[1] for x in new)
    nnorm = {norm(x[1]) for x in new} - {""}
    seen = collections.Counter()
    out = []
    for _, t, s, h in old:
        rank = seen[t]; seen[t] += 1
        if len(t) < 25 or len(secs[t]) > 1:
            out.append("R")
        elif ncount[t]:
            out.append("K1" if rank < ncount[t] else "K3")
        elif norm(t) and norm(t) in nnorm:
            out.append("K2")
        elif SEP.match(t) or not norm(t):
            out.append("X1")
        else:
            out.append("R")
    return old, new, out


def systematic_pps(units, n, rng):
    """units: [(key, size)]. Returns {key: inclusion probability} for n draws without replacement."""
    units = [u for u in units if u[1] > 0]
    sel, cert = {}, []
    while True:
        tot = sum(s for k, s in units if k not in sel)
        m = n - len(sel)
        new_cert = [k for k, s in units if k not in sel and m > 0 and m * s / tot >= 1]
        if not new_cert:
            break
        for k in new_cert:
            sel[k] = 1.0
    rest = [(k, s) for k, s in units if k not in sel]
    m = n - len(sel)
    if m <= 0 or not rest:
        return sel
    tot = sum(s for _, s in rest)
    rng.shuffle(rest)
    step = tot / m
    start = rng.random() * step
    pts, acc, j = [start + i * step for i in range(m)], 0.0, 0
    for k, s in rest:
        lo, acc = acc, acc + s
        while j < len(pts) and pts[j] < acc:
            sel[k] = m * s / tot
            j += 1
    return sel


def main(d):
    out = os.path.join(d, "sample")
    os.makedirs(out, exist_ok=True)
    rng = random.Random(SEED)
    acc = {}
    for r in csv.DictReader(open(os.path.join(d, "gate0", "calls.csv"))):
        if r["status"] == "exact":  # installed exactly as written (Gate 0, 11-29)
            acc[r["call_id"]] = r
    counts = {}
    fc = open(os.path.join(out, "call_counts.csv"), "w", newline="")
    w = csv.writer(fc)
    w.writerow(["call_id", "agent", "period", "old_lines", "K1", "K3", "K2", "X1", "R", "old_chars", "new_chars"])
    for r in texts(d):
        a = acc.get(r["call_id"])
        if not a:
            continue
        _, _, cs = codes(r["old"], r["new"])
        c = collections.Counter(cs)
        counts[r["call_id"]] = (a["agent"], a["period"], c)
        w.writerow([r["call_id"], a["agent"], a["period"], len(cs), c["K1"], c["K3"], c["K2"], c["X1"], c["R"],
                    len(r["old"]), len(r["new"])])
    fc.close()
    print("accepted calls coded", len(counts), flush=True)

    # breadth allocation
    cells = collections.defaultdict(list)
    for cid, (ag, p, c) in counts.items():
        cells[(ag, p)].append((cid, c["R"]))
    floor = {k: (2 * FLOOR if k[0] in OVERSAMPLE else FLOOR) for k in cells}
    rtot = {k: sum(s for _, s in v) for k, v in cells.items()}
    rest = BREADTH - sum(floor.values())
    allr = sum(rtot.values())
    alloc = {k: floor[k] + max(0, round(rest * rtot[k] / allr)) for k in cells}
    alloc = {k: min(n, rtot[k]) for k, n in alloc.items()}
    lines_want = {}  # call_id -> list of (component, n_lines, p_line, extra)
    cw = csv.writer(open(os.path.join(out, "cells.csv"), "w", newline=""))
    cw.writerow(["agent", "period", "rewrites", "R_lines", "n_lines", "p_line"])
    for k in sorted(cells):
        units, n = cells[k], alloc[k]
        nrew = sum(1 for _, s in units if s > 0)
        if n == 0:
            continue
        per = max(1, math.ceil(n / nrew))
        nr = math.ceil(n / per)
        sel = systematic_pps(units, nr, rng)
        size = dict(units)
        for cid, pi in sel.items():
            m = min(per, size[cid])
            lines_want.setdefault(cid, []).append(("breadth", m, pi * m / size[cid], f"{k[0]}|{k[1]}"))
        cw.writerow([k[0], k[1], nrew, rtot[k], n, round(nr * per / rtot[k], 6)])
    # screen and audit: two-stage equal-probability line draws within (period, pool)
    def draw(pool_codes, n, period, comp, cond=None):
        units = [(cid, sum(c[x] for x in pool_codes)) for cid, (ag, p, c) in counts.items() if p == period]
        units = [u for u in units if u[1] > 0]
        tot = sum(s for _, s in units)
        keys, cum = [], []
        a = 0
        for cid, s in units:
            a += s; keys.append(cid); cum.append(a)
        import bisect
        for _ in range(n):
            x = rng.random() * tot
            cid = keys[bisect.bisect_right(cum, x)]
            lines_want.setdefault(cid, []).append((comp, 1, n / tot, "|".join(pool_codes)))
    for p in ("A", "B", "C"):
        draw(("R",), SCREEN_R, p, "screen_R")
        draw(("K1", "K2", "K3"), SCREEN_S, p, "screen_S")
    # audit: draw from the whole population (all periods) with a pooled equal-probability two-stage design
    def draw_all(code, n, comp):
        units = [(cid, c[code]) for cid, (ag, p, c) in counts.items() if c[code] > 0]
        tot = sum(s for _, s in units)
        import bisect
        keys, cum, a = [], [], 0
        for cid, s in units:
            a += s; keys.append(cid); cum.append(a)
        for _ in range(n):
            cid = keys[bisect.bisect_right(cum, rng.random() * tot)]
            lines_want.setdefault(cid, []).append((comp, 1, n / tot, code))
    draw_all("K1", 400, "audit_K1_pool")  # 60 random and the 40-line risk stratum are chosen from these
    draw_all("K2", 25, "audit_K2")
    draw_all("K3", 25, "audit_K3")

    # second pass: pick the actual lines
    fo = open(os.path.join(out, "lines.jsonl"), "w")
    n_out = collections.Counter()
    for r in texts(d):
        want = lines_want.get(r["call_id"])
        if not want:
            continue
        ag, p, _ = counts[r["call_id"]]
        old, new, cs = codes(r["old"], r["new"])
        newsec = {}
        for _, t, s, _h in new:
            newsec.setdefault(t, s)
        for comp, m, pl, extra in want:
            if comp in ("breadth", "screen_R"):
                pool = [i for i, x in enumerate(cs) if x == "R"]
            elif comp == "screen_S":
                pool = [i for i, x in enumerate(cs) if x in ("K1", "K2", "K3")]
            else:
                pool = [i for i, x in enumerate(cs) if x == extra]
            for i in rng.sample(pool, min(m, len(pool))):
                _, t, s, h = old[i]
                risk = comp == "audit_K1_pool" and (len(t) < 60 or t.lstrip().startswith("|") or newsec.get(t, s) != s)
                rec = {"component": comp, "call_id": r["call_id"], "pos": i, "agent": ag, "period": p,
                       "cell": f"{ag}|{p}", "code": cs[i], "p": pl, "risk": risk, "text": t, "section": s,
                       "is_heading": h, "before": [x[1] for x in old[max(0, i - 3):i]],
                       "after": [x[1] for x in old[i + 1:i + 4]]}
                fo.write(json.dumps(rec) + "\n")
                n_out[comp] += 1
    fo.close()
    s = [f"accepted calls {len(counts)}; cells {len(cells)}; breadth allocation {sum(alloc.values())}",
         "lines drawn: " + ", ".join(f"{k} {v}" for k, v in sorted(n_out.items()))]
    tot = collections.Counter()
    for _, _, c in counts.values():
        tot.update(c)
    s.append("script stage, all lines: " + ", ".join(f"{k} {v}" for k, v in tot.most_common()))
    open(os.path.join(out, "summary.txt"), "w").write("\n".join(s) + "\n")
    print("\n".join(s))


if __name__ == "__main__":
    main(sys.argv[1])
