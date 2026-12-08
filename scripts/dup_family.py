"""Duplicate copies in memory by model family, before and after the 2026-10-06 notes-prompt change.
Added 2026-12-05 (follow-up on the family result "Gemini memories carry stacked duplicate copies").

A duplicate is script code K3 (sample_build.codes): a line of 25+ characters, all copies under one section,
held more times in the old memory than in the new one; each extra copy is one K3 line.

Context (dataset CHANGELOG 2026-10-06): the session-notes prompt had said "record EVERYTHING ... as long and
detailed as possible", which "led some agents to summarise their memory in the appended memory additions";
the prompt was changed that day (first seen 10-06 09:00 PT, memory_prompts/VERSIONS.md). "Before" = rewrites
on Pacific days up to 10-05, "after" = 10-06 on. (The study's period A runs to 10-06, so it is not used here.)

Inputs: sample/call_counts.csv (K3 census, every accepted rewrite), eci_by_agent.csv, and
production/dup_mechanism.csv (dup_mechanism.py: where each K3 line's earlier copy sits).
Sections of the output:
  1. per agent: duplicate share of old lines, before (A) and after (B, C) the change; first rewrite date
  2. after the change: family medians, agents at 5% or more, KW4 permutation p on per-agent shares
  3. mechanism by family: share of duplicate lines whose earlier copy is in an earlier session segment
     (segments split at the platform's "PREVIOUS (NOW ENDED) SESSION" headers), share in runs of 10+
     consecutive duplicate lines (whole blocks), rewrites whose memory holds two identical adjacent session
     segments (the signature of the pre-09-17 platform re-append fault)
  4. compression with duplicates removed: new chars / old chars, and the same with the old memory's chars cut
     by its duplicate line share (an approximation: line share stands in for character share); family
     medians, KW4 p, and KW4 p on residuals of rank(measure) on rank(ECI)
Usage: python -I scripts/dup_family.py data/derived/rewrites > data/derived/rewrites/production/dup_family_v0.txt"""
import collections, csv, os, statistics, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from family_compare import fam, kw_p, FAMS  # noqa: E402
from capability_exclusions import avg_rank  # noqa: E402


CHANGE = "2026-10-06"


def med(v):
    return statistics.median(v) if v else float("nan")


def main(d):
    calls = list(csv.DictReader(open(os.path.join(d, "sample", "call_counts.csv"))))
    eci = {r["agent"]: float(r["eci"]) for r in csv.DictReader(open(os.path.join(d, "eci_by_agent.csv"))) if r["eci"]}
    first = {r["call_id"]: r["pt_date"] for r in csv.DictReader(open(os.path.join(d, "rewrite_calls_distinct.csv")))}
    agg = collections.defaultdict(lambda: collections.Counter())
    start = {}
    for r in calls:
        a, post = r["agent"], first[r["call_id"]] >= CHANGE
        k = agg[(a, post)]
        k["lines"] += int(r["old_lines"]); k["K3"] += int(r["K3"]); k["calls"] += 1
        k["old_chars"] += int(r["old_chars"]); k["new_chars"] += int(r["new_chars"])
        k["old_nodup"] += int(r["old_chars"]) * (1 - int(r["K3"]) / int(r["old_lines"]))
        day = first.get(r["call_id"], "")
        if day and (a not in start or day < start[a]):
            start[a] = day
    agents = sorted({a for a, _ in agg}, key=lambda a: (FAMS.index(fam(a)), a))
    share = lambda k: k["K3"] / k["lines"] if k["lines"] else None

    print("1. DUPLICATE SHARE OF OLD LINES PER AGENT, before the 10-06 prompt change (to 10-05) and after (10-06 on)")
    print(f"   {'agent':22s} {'family':7s} {'first rewrite':13s} {'before':>8s} {'after':>8s} {'rewrites after':>15s}")
    for a in agents:
        b, p = agg.get((a, False)), agg.get((a, True))
        sb = f"{share(b):.1%}" if b else "-"
        sp = f"{share(p):.1%}" if p else "-"
        print(f"   {a:22s} {fam(a):7s} {start.get(a, ''):13s} {sb:>8s} {sp:>8s} {p['calls'] if p else 0:>15,}")

    print("\n2. AFTER THE CHANGE (10-06 on, pooled per agent)")
    post = {a: share(agg[(a, True)]) for a in agents if (a, True) in agg}
    for f in FAMS:
        v = [s for a, s in post.items() if fam(a) == f]
        print(f"   {f:7s} n {len(v):2d}: median {med(v):.1%} (min {min(v):.1%}, max {max(v):.1%}); "
              f"agents at 5% or more: {sum(x >= 0.05 for x in v)}")
    h, p = kw_p(list(post.values()), [fam(a) for a in post])
    print(f"   KW4 H {h:.1f}, permutation p {p:.4f} ({len(post)} agents)")
    pre = {a: share(agg[(a, False)]) for a in agents if (a, False) in agg}
    h, p = kw_p(list(pre.values()), [fam(a) for a in pre])
    print(f"   before the change, for reference: KW4 H {h:.1f}, permutation p {p:.4f} ({len(pre)} agents); "
          + ", ".join(f"{f} median {med([s for a, s in pre.items() if fam(a) == f]):.1%}" for f in FAMS))

    print("\n3. MECHANISM (dup_mechanism.csv)")
    mech = list(csv.DictReader(open(os.path.join(d, "production", "dup_mechanism.csv"))))
    for label, keep in (("all periods", lambda r: True), ("before the change", lambda r: first[r["call_id"]] < CHANGE),
                        ("after the change", lambda r: first[r["call_id"]] >= CHANGE)):
        print(f"   {label}:")
        for f in FAMS:
            rs = [r for r in mech if fam(r["agent"]) == f and keep(r)]
            k3 = sum(int(r["K3"]) for r in rs)
            if not k3:
                print(f"     {f:7s} no duplicate lines"); continue
            cross = sum(int(r["cross"]) for r in rs) / k3
            run = sum(int(r["in_long_run"]) for r in rs) / k3
            ident = sum(int(r["identical_adjacent_segments"]) > 0 for r in rs)
            print(f"     {f:7s} duplicate lines {k3:,}: earlier copy in an earlier session {cross:.1%}; in runs of 10+ "
                  f"{run:.1%}; rewrites with two identical adjacent session segments {ident:,} of {len(rs):,}")

    print("\n4. COMPRESSION WITH DUPLICATES REMOVED (all periods, per agent)")
    rows = []
    for a in agents:
        k = agg[(a, False)] + agg[(a, True)]
        rows.append((a, k["new_chars"] / k["old_chars"], k["new_chars"] / k["old_nodup"]))
    for i, name in ((1, "new / old chars"), (2, "new / old chars less duplicates (approx.)")):
        print(f"   {name}: " + ", ".join(f"{f} {med([r[i] for r in rows if fam(r[0]) == f]):.2f}" for f in FAMS))
        h, p = kw_p([r[i] for r in rows], [fam(r[0]) for r in rows])
        re_ = [r for r in rows if r[0] in eci]
        ry, rz = avg_rank([r[i] for r in re_]), avg_rank([eci[r[0]] for r in re_])
        k = np.polyfit(rz, ry, 1)
        _, pa = kw_p(list(ry - np.polyval(k, rz)), [fam(r[0]) for r in re_])
        print(f"     KW4 p {p:.4f}; ECI-adjusted p {pa:.4f} (n {len(re_)})")


if __name__ == "__main__":
    main(sys.argv[1])
