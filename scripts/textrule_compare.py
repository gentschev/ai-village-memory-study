"""The Village Ethogram's text-matching rule run on this study's accepted rewrites, against this study's labels.
Added 2026-12-04 (study lead's approval of 12-04: a replication of the earlier method, not a measure of ours).

Their rule (github.com/justinshenk/ai-village-ethogram, analysis/memory_rewrite.py, copy in
data/derived/stage2_prep_2026-12/prior/eth_memory_rewrite.py), reproduced here: strip leading bullets, digits and
marks from each line, collapse spaces, keep lines of 25 or more characters, one entry per distinct lowercased
line; an old line is "verbatim" when the same entry is in the new memory, "paraphrase" when some new line has
word-set Jaccard of at least 0.6 with it (words = runs of 3 or more letters or digits), otherwise "lost".
Differences from their run that remain: they compare every pair of consecutive saved versions (appends
included, an 8% sample, through mid-September); here the pairs are the accepted rewrite calls of 09-01 to 11-23.

Part 1, their units: distinct qualifying old lines per rewrite, shares by period.
Part 2, our units: every old line occurrence gets their class (or "short" when their rule skips it) beside our
script-stage code (census), and each breadth-sample line gets their class beside the reader's roll-up
(weighted by 1 / p, labels reconciled as in estimate.py).
Outputs: production/textrule_compare_v0.txt, production/textrule_lines.csv (breadth lines with both labels).
Usage: python -I scripts/textrule_compare.py data/derived/rewrites"""
import collections, csv, glob, io, json, multiprocessing, os, re, sys
import zstandard
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from label_rules import reconcile  # noqa: E402
from sample_build import codes  # noqa: E402
from estimate import ROLL  # noqa: E402

WORD = re.compile(r"[a-z0-9]{3,}")
CLS = ("verbatim", "paraphrase", "lost", "short")


def eth_norm(ln):
    ln = re.sub(r"^[\s>*#\-\d.()]+", "", ln).strip()
    return re.sub(r"\s+", " ", ln)


def eth_lines(lines):
    out = {}
    for ln in lines:
        n = eth_norm(ln)
        if len(n) >= 25:
            out[n.lower()] = n
    return out


class Matcher:
    """Their paraphrase test against one new memory, with a size prefilter (Jaccard >= 0.6 needs the smaller
    word set to be at least 0.6 of the larger) and a cache; same answers as the full scan."""

    def __init__(self, cur):
        self.cur = cur
        self.by_size = collections.defaultdict(list)
        for k in cur:
            s = frozenset(WORD.findall(k))
            self.by_size[len(s)].append(s)
        self.cache = {}

    def cls(self, text):
        n = eth_norm(text)
        if len(n) < 25:
            return "short"
        k = n.lower()
        if k in self.cache:
            return self.cache[k]
        if k in self.cur:
            r = "verbatim"
        else:
            ws = frozenset(WORD.findall(k))
            r, m = "lost", len(ws)
            if m:
                for size, sets in self.by_size.items():
                    if size * 10 < m * 6 or m * 10 < size * 6:
                        continue
                    for s in sets:
                        i = len(ws & s)
                        if i * 10 >= 6 * (m + size - i):
                            r = "paraphrase"
                            break
                    if r == "paraphrase":
                        break
        self.cache[k] = r
        return r


def work(args):
    f, acc, want = args
    theirs = collections.Counter()   # (period, agent, class), their units
    ours = collections.Counter()     # (period, our code, class), our units
    samp = []
    with open(f, "rb") as fh:
        for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf-8"):
            r = json.loads(line)
            a = acc.get(r["call_id"])
            if not a:
                continue
            ag, per = a
            old, new, cs = codes(r["old"], r["new"])
            m = Matcher(eth_lines([x[1] for x in new]))
            for k in eth_lines([x[1] for x in old]):
                theirs[(per, ag, m.cls(k))] += 1
            w = want.get(r["call_id"], {})
            for (pos, t, _s, _h), c in zip(old, cs):
                k = m.cls(t)
                ours[(per, c, k)] += 1
                if pos in w:
                    samp.append((w[pos], k, t))
    return theirs, ours, samp


def main(d):
    acc = {r["call_id"]: (r["agent"], r["period"]) for r in csv.DictReader(open(os.path.join(d, "gate0", "calls.csv")))
           if r["status"] == "exact"}
    key = {k["vid"]: k for k in json.load(open(os.path.join(d, "production", "key.json")))}
    lab = {}
    for o in map(json.loads, open(os.path.join(d, "production", "reader_v4_complete.jsonl"))):
        lab[o["item_id"]] = reconcile(o)[0]
    want = collections.defaultdict(dict)
    for v, k in key.items():
        if k["src"] == "breadth":
            want[k["call_id"]][k["pos"]] = v
    files = sorted(glob.glob(os.path.join(d, "texts", "*.jsonl.zst")))
    theirs, ours, samp = collections.Counter(), collections.Counter(), []
    with multiprocessing.Pool(10) as pool:
        for t, o, s in pool.imap_unordered(work, [(f, acc, dict(want)) for f in files]):
            theirs.update(t); ours.update(o); samp.extend(s)
    out = [f"accepted rewrites {len(acc)}; breadth lines matched {len(samp)} of {sum(len(w) for w in want.values())}"]
    pct = lambda x, n: f"{100 * x / n:5.1f}%" if n else "   n/a"

    out.append("\nPART 1. Their rule in their units (distinct old lines of 25+ characters per rewrite)")
    out.append("  published by them (all consecutive versions through mid-September): verbatim 76.5%, paraphrase 8.4%, lost 15.1%")
    for per in ("A", "B", "C", "all"):
        c = collections.Counter()
        for (p, _ag, k), n in theirs.items():
            if per in ("all", p):
                c[k] += n
        n = sum(c.values())
        out.append(f"  period {per:<3} lines {n:>10,}: verbatim {pct(c['verbatim'], n)}  paraphrase {pct(c['paraphrase'], n)}  lost {pct(c['lost'], n)}")
    # agent-equal mean of their lost share, for comparison with agent-level reading
    ag = collections.defaultdict(collections.Counter)
    for (_p, a, k), n in theirs.items():
        ag[a][k] += n
    shares = sorted(c["lost"] / sum(c.values()) for c in ag.values())
    out.append(f"  per agent, their lost share: min {100 * shares[0]:.0f}%, median {100 * shares[len(shares) // 2]:.0f}%, max {100 * shares[-1]:.0f}% ({len(shares)} agents)")

    out.append("\nPART 2. Our units (every old line occurrence). Rows: this study; columns: their rule")
    rows = []
    with open(os.path.join(d, "production", "textrule_lines.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["vid", "agent", "period", "weight", "our_outcome", "our_rollup", "their_class", "text"])
        for v, k, t in samp:
            kk = key[v]
            rows.append((kk["period"], 1 / kk["p"], ROLL[lab[v]], k, kk["agent"]))
            w.writerow([v, kk["agent"], kk["period"], f"{1 / kk['p']:.2f}", lab[v], ROLL[lab[v]], k, t])
    for per in ("A", "B", "C", "all"):
        tab = collections.defaultdict(collections.Counter)
        cen_R = collections.Counter()
        for (p, c, k), n in ours.items():
            if per not in ("all", p):
                continue
            if c == "R":
                cen_R[k] += n
            else:
                tab["not judged" if c == "X1" else "same (script)"][k] += n
        est_R = collections.Counter()
        for p, wt, ro, k, _a in rows:
            if per in ("all", p):
                tab[("same (reader)" if ro == "same" else ro)][k] += wt
                est_R[k] += wt
        order = ["same (script)", "same (reader)", "updated", "changed", "gone", "not judged"]
        tot = sum(sum(c.values()) for c in tab.values())
        out.append(f"\n  period {per}: {tot:,.0f} line occurrences (reader-pool rows are weighted sample estimates)")
        out.append("    share of all lines        " + "".join(f"{k:>11}" for k in CLS) + "      total")
        for r in order:
            c = tab[r]
            out.append(f"    {r:<26}" + "".join(f"{pct(c[k], tot):>11}" for k in CLS) + f"{pct(sum(c.values()), tot):>11}")
        col = {k: sum(tab[r][k] for r in order) for k in CLS}
        out.append(f"    {'total':<26}" + "".join(f"{pct(col[k], tot):>11}" for k in CLS))
        out.append("    check, reader pool by their class, census against weighted sample: "
                   + "; ".join(f"{k} {cen_R[k]:,} / {est_R[k]:,.0f}" for k in CLS))
        content = [r for r in order if r != "not judged"]
        out.append("    what this study finds for the lines their rule puts in each class (content lines only):")
        for k in CLS:
            n = sum(tab[r][k] for r in content)
            same = tab["same (script)"][k] + tab["same (reader)"][k]
            out.append(f"      their {k:<10} ({pct(n, sum(sum(tab[r][x] for x in CLS) for r in content))} of content lines): "
                       f"same {pct(same, n)}, updated {pct(tab['updated'][k], n)}, changed {pct(tab['changed'][k], n)}, gone {pct(tab['gone'][k], n)}")
        out.append("    what their rule says about the lines this study puts in each outcome:")
        for r in ("same", "updated", "changed", "gone"):
            c = collections.Counter()
            for rr in ([r] if r != "same" else ["same (script)", "same (reader)"]):
                c.update(tab[rr])
            n = sum(c.values())
            out.append(f"      our {r:<8}: " + ", ".join(f"{k} {pct(c[k], n)}" for k in CLS))
        nsamp = collections.Counter((ro, k) for p, _w, ro, k, _a in rows if per in ("all", p))
        out.append("    unweighted sample counts (our roll-up, their class): "
                   + "; ".join(f"{a}/{b} {n}" for (a, b), n in sorted(nsamp.items())))
    txt = "\n".join(out)
    open(os.path.join(d, "production", "textrule_compare_v0.txt"), "w").write(txt + "\n")
    print(txt)


if __name__ == "__main__":
    main(sys.argv[1])
