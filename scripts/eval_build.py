"""Memory-comparison eval set (added 2026-11-27; method in codebook/memory-comparison-v0.md).
Two stages.
  select:   picks 100 natural items, stratified by the earlier reader judgment (used only to stratify), line
            type, agent and period; and a pool of word-for-word lines for planted edits. Writes
            eval/natural.jsonl and eval/planted_pool.jsonl.
  assemble: reads eval/planted_edits_script.json (format and deletion, made by script) and
            eval/planted_edits_agent.json (the rest, written by an AI writer and checked by hand),
            applies each edit to a copy of that rewrite's new memory, and writes eval/items.jsonl (all 150
            items with full old context and full new memory), eval/split.csv (dev/test, Greg's calibration
            subset), and per-item page data under eval/page/items/.
Gold labels are NOT written here: planted items carry their intended answer in a separate file
(eval/planted_answers.csv) that the labeling page never sees.
Usage: python -I scripts/eval_build.py select|assemble data/derived/rewrites"""
import csv, difflib, json, os, random, sys
from collections import Counter, defaultdict
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from format_norm import norm  # noqa: E402
from identifiers import id_candidates, identifiers  # noqa: E402
from agent_roles import role_at  # noqa: E402

SEED = 20261127
NAT_QUOTA = {"REWORDED": 20, "PARTIAL": 18, "ABSENT": 16, "UPDATED": 12, "DUPLICATE": 6, "UNCLEAR": 4,
             "FORMAT": 4, "OTHER_CHANGED": 16, "VERBATIM": 4}
CTX = 3


def load(d):
    full = {}
    for l in open(os.path.join(d, "eval", "rewrites_full.jsonl")):
        r = json.loads(l); full[r["call_id"]] = r
    key = {}
    for k in ("coding_key", "coding_all_key"):
        for l in open(os.path.join(d, k, "key.jsonl")):
            r = json.loads(l); key[r["id"]] = r
    m = pd.read_csv(os.path.join(d, "coding_all_key", "lines_weighted.csv"))
    m["id"] = m["id"].astype(str).str.strip("`")
    fm = pd.read_csv(os.path.join(d, "coding_all_key", "format_match.csv"))[["id", "fmt"]]
    m = m.merge(fm, on="id", how="left")
    m["pos"] = m.id.map(lambda i: key[i]["pos"])
    m["period"] = m.id.map(lambda i: key[i]["period"])
    m = m[m.call_id.isin(full)].copy()
    return full, m


def stratum(r):
    if isinstance(r.judgment, str):
        return r.judgment
    if r.status == "verbatim":
        return "VERBATIM"
    return "FORMAT" if r.fmt is True else "OTHER_CHANGED"


def pick(df, n, rng, per_agent, cap=3):
    rows = df.sample(frac=1, random_state=rng.randint(0, 10**6))
    by_p = defaultdict(list)
    for r in rows.itertuples():
        by_p[r.period].append(r)
    out, order = [], sorted(by_p)
    while len(out) < n and any(by_p.values()):
        for p in order:
            while by_p[p]:
                r = by_p[p].pop()
                if per_agent[r.agent] < cap:
                    per_agent[r.agent] += 1; out.append(r); break
            if len(out) >= n:
                break
    return out


def select(d):
    full, m = load(d)
    m["stratum"] = [stratum(r) for r in m.itertuples()]
    rng = random.Random(SEED)
    per_agent = Counter()
    nat = []
    for s, n in NAT_QUOTA.items():
        got = pick(m[m.stratum == s], n, rng, per_agent)
        print(s, len(got), "of", n)
        nat += [{"src": "natural", "stratum": s, "id": r.id, "call_id": r.call_id, "pos": int(r.pos),
                 "agent": r.agent, "period": r.period, "primary": r.primary} for r in got]
    json.dump(nat, open(os.path.join(d, "eval", "natural.json"), "w"), indent=0)
    used = {(x["call_id"], x["pos"]) for x in nat}
    pool = []
    for r in m[(m.status == "verbatim") & m.primary.isin(["RULE", "FACT", "PLAN", "STATE"])].sample(
            frac=1, random_state=SEED).itertuples():
        f = full[r.call_id]
        old = [x[1] for x in f["old"]]; new = [x[1] for x in f["new"]]
        t = old[r.pos]
        if (r.call_id, r.pos) in used or not 40 <= len(t) <= 400 or f["old"][r.pos][3]:
            continue
        if old.count(t) != 1 or new.count(t) != 1:
            continue
        j = new.index(t)
        nxt = next((x for x in f["new"][j + 1:j + 3] if not x[3]), None)
        pool.append({"id": r.id, "call_id": r.call_id, "pos": int(r.pos), "agent": r.agent, "period": r.period,
                     "primary": r.primary, "text": t, "section": f["old"][r.pos][2], "new_pos": j,
                     "next_new": nxt[1] if nxt else None, "next_new_pos": nxt[0] if nxt else None})
    # keep the pool varied: at most 4 lines per agent
    cnt, keep = Counter(), []
    for p in pool:
        if cnt[p["agent"]] < 4:
            cnt[p["agent"]] += 1; keep.append(p)
    json.dump(keep[:160], open(os.path.join(d, "eval", "planted_pool.json"), "w"), indent=1)
    print("natural", len(nat), "pool", len(keep[:160]), "agents in pool", len(cnt))


def candidates(line, new, k=8):
    q = line.lower()
    sc = []
    for p, t, s, h in new:
        if h:
            continue
        sm = difflib.SequenceMatcher(None, q, t.lower(), autojunk=False)
        sc.append((sm.ratio(), p))
    return [p for _, p in sorted(sc, reverse=True)[:k]]


def apply_edit(new, e, pool_row):
    """new: list of [pos, text, section, is_heading]; returns edited copy re-indexed, and gold new positions."""
    j = pool_row["new_pos"]
    texts = [x[1] for x in new]
    assert texts[j] == pool_row["text"], e["item"]
    t = e["type"]
    if t == "deleted":
        rep, span = [], [j]
    elif t == "merged":
        k = pool_row["next_new_pos"]
        rep, span = [e["new_lines"][0]], [j, k]
    else:
        rep, span = e["new_lines"], [j]
    out, gold = [], []
    for x in new:
        if x[0] in span:
            if x[0] == span[0]:
                for r in rep:
                    gold.append(len(out)); out.append([len(out), r, x[2], False])
            continue
        out.append([len(out), x[1], x[2], x[3]])
    if t in ("deleted", "different_item"):
        gold = []
    return out, gold


def assemble(d):
    created = {r["call_id"]: r["created_at"] for r in csv.DictReader(open(os.path.join(d, "rewrite_calls_distinct.csv")))}
    full, _ = load(d)
    nat = json.load(open(os.path.join(d, "eval", "natural.json")))
    pool = {p["id"]: p for p in json.load(open(os.path.join(d, "eval", "planted_pool.json")))}
    edits = json.load(open(os.path.join(d, "eval", "planted_edits_script.json"))) + \
        json.load(open(os.path.join(d, "eval", "planted_edits_agent.json")))
    items, answers = [], []
    for x in nat:
        f = full[x["call_id"]]
        items.append({**x, "new": f["new"]})
    for e in edits:
        p = pool[e["source_id"]]
        new, gold = apply_edit(full[p["call_id"]]["new"], e, p)
        items.append({"src": "planted", "stratum": e["type"], "id": p["id"], "call_id": p["call_id"], "pos": p["pos"],
                      "agent": p["agent"], "period": p["period"], "primary": p["primary"], "new": new})
        answers.append({"source_id": p["id"], "type": e["type"], "gold": e["gold"], "gold_new_pos": " ".join(map(str, gold)),
                        "lost_or_direction": e.get("detail", ""), "rationale": e.get("rationale", "")})
    rng = random.Random(SEED)
    rng.shuffle(items)
    # dev/test: alternate within stratum; Greg's 30 from dev, spread over strata
    by_s = defaultdict(list)
    for it in items:
        by_s[(it["src"], it["stratum"])].append(it)
    for grp in by_s.values():
        for i, it in enumerate(grp):
            it["split"] = "dev" if i % 2 == 0 else "test"
    for i, it in enumerate(items):
        it["item_id"] = f"E{i + 1:03d}"
    greg = []
    nat_dev = [it for it in items if it["split"] == "dev" and it["src"] == "natural"]
    pl_dev = [it for it in items if it["split"] == "dev" and it["src"] == "planted"
              and it["stratum"] not in ("format", "deleted")]  # script-made edits: no calibration value
    for pool_, n in ((nat_dev, 20), (pl_dev, 10)):
        seen = defaultdict(list)
        for it in pool_:
            seen[it["stratum"]].append(it)
        while sum(1 for g in greg if g["src"] == pool_[0]["src"]) < n and any(seen.values()):
            for s in sorted(seen):
                if seen[s] and sum(1 for g in greg if g["src"] == pool_[0]["src"]) < n:
                    greg.append(seen[s].pop(0))
    gids = {g["item_id"] for g in greg}
    pd_dir = os.path.join(d, "eval", "page", "items")
    os.makedirs(pd_dir, exist_ok=True)
    with open(os.path.join(d, "eval", "items.jsonl"), "w") as fo, \
            open(os.path.join(d, "eval", "split.csv"), "w", newline="") as fs:
        w = csv.writer(fs)
        w.writerow(["item_id", "src", "stratum", "id", "call_id", "pos", "agent", "period", "primary", "split", "greg"])
        for it in items:
            f = full[it["call_id"]]
            old = f["old"]
            ctx = {"line": old[it["pos"]][1], "section": old[it["pos"]][2],
                   "before": [o[1] for o in old[max(0, it["pos"] - CTX):it["pos"]]],
                   "after": [o[1] for o in old[it["pos"] + 1:it["pos"] + 1 + CTX]]}
            cand = candidates(ctx["line"], it["new"])
            idc, ids = id_candidates(ctx["line"], it["new"])
            it["role"] = role_at(it["agent"], created[it["call_id"]])
            rec = {"item_id": it["item_id"], "agent": it["agent"], "role": it["role"], **ctx, "new": [[x[0], x[1], x[3]] for x in it["new"]],
                   "candidates": cand, "id_candidates": idc, "shared_ids": ids,
                   "line_ids": sorted(identifiers(ctx["line"]))}
            fo.write(json.dumps({**it, **ctx, "candidates": cand, "id_candidates": idc, "shared_ids": ids,
                   "line_ids": sorted(identifiers(ctx["line"]))}) + "\n")
            w.writerow([it["item_id"], it["src"], it["stratum"], it["id"], it["call_id"], it["pos"], it["agent"],
                        it["period"], it["primary"], it["split"], int(it["item_id"] in gids)])
            if it["item_id"] in gids:
                json.dump(rec, open(os.path.join(pd_dir, it["item_id"] + ".json"), "w"))
    json.dump(sorted(gids), open(os.path.join(d, "eval", "page", "greg_items.json"), "w"))
    src_to_item = {it["id"] + "|" + it["src"]: it["item_id"] for it in items}
    with open(os.path.join(d, "eval", "planted_answers.csv"), "w", newline="") as fa:
        w = csv.DictWriter(fa, ["item_id"] + list(answers[0].keys()))
        w.writeheader()
        for a in answers:
            w.writerow({"item_id": src_to_item[a["source_id"] + "|planted"], **a})
    print("items", len(items), "greg", len(gids), Counter((g["src"], g["stratum"]) for g in greg))


if __name__ == "__main__":
    {"select": select, "assemble": assemble}[sys.argv[1]](sys.argv[2])
