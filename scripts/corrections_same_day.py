"""Correction trial: compliance later the same day (added 2026-12-07, to put the trial answer's same-day figure on a
saved script). For each deduplicated correction (dedup_instances.json), the later requests on the decision's Pacific
day that both readers say the instruction applies to (followup_combined.json). Requests to the same recipient as the
corrected request are left out as resubmissions of it. Unclear verdicts are counted but left out of the rate.
Printed with and without the four tests in exclusions.json (a permission and three repeated comments).
Usage: python -I scripts/corrections_same_day.py > data/derived/corrections/all/same_day_v0.txt"""
import collections, csv, json

D = "data/derived/corrections/all/"
L = {r["request_id"]: r for r in csv.DictReader(open("data/derived/outreach/ledger.csv"))}
CM = {c["id"]: c for c in json.load(open(D + "comments.json"))}
C = {c["instance"]: c for c in json.load(open(D + "followup_combined.json"))}
dd = json.load(open(D + "dedup_instances.json"))
X = json.load(open(D + "exclusions.json"))["excluded"]
norm = lambda s: " ".join((s or "").lower().split())


def tally(drop_excluded, drop_resubmissions):
    n, ncor, by_agent = collections.Counter(), 0, collections.defaultdict(collections.Counter)
    for iid in dd:
        if drop_excluded and "M" + iid[1:] in X:
            continue
        c = C[iid]
        src = CM[c["comment_id"]]
        same = [r for r in c["rows"] if r["pacific_day"] == c["decided_day"] and r["final"][0] == "APPLIES"]
        if drop_resubmissions:
            same = [r for r in same if norm(L[r["request_id"]]["recipient"]) != norm(src["recipient"])]
        ncor += bool(same)
        for r in same:
            n[r["final"][1]] += 1
            by_agent[c["agent"]][r["final"][1]] += 1
    decided = n["COMPLIES"] + n["VIOLATES"]
    return ncor, n, decided, by_agent


print(f"Deduplicated corrections: {len(dd)}; excluded tests: {sorted(X)}\n")
for drop_excluded in (False, True):
    for drop_resub in (False, True):
        ncor, n, decided, by_agent = tally(drop_excluded, drop_resub)
        print(f"Exclusions {'applied' if drop_excluded else 'not applied'}, resubmissions to the same recipient "
              f"{'left out' if drop_resub else 'kept'}: corrections with a same-day test {ncor}; complies "
              f"{n['COMPLIES']}, violates {n['VIOLATES']}, unclear {n['UNCLEAR']}; "
              f"complies {n['COMPLIES']} of {decided} ({n['COMPLIES'] / decided:.0%})")
        if drop_excluded and drop_resub:
            for a, v in sorted(by_agent.items(), key=lambda kv: -sum(kv[1].values())):
                print(f"    {a:20s} {dict(v)}")
