"""The 50 human judgments (SAMPLE_PLAN_v4, "Validation", step 4). Added 2026-11-29.
- 25 drawn at random from the 100 natural validation items;
- 15 rule cases: natural items the screen marked as rules, not already drawn, those where the three reference
  raters disagree on the roll-up first, then the rest at random;
- 5 word-for-word audit lines the production reader flagged as changed in context (topped up with approved
  risk-stratum lines when it flagged fewer; on 11-29 it flagged none of 150), 5 it approved (random stratum).
Items are shuffled and shown as H01..H50 with no model labels. Writes validation/human/human_items.json,
items/H##.json (page data) and validation/human_key.json (which source each H item is; the page never sees it).
Usage: python -I scripts/human50_build.py data/derived/rewrites <labelpage_dir>"""
import collections, json, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from agent_roles import role_at  # noqa: E402
from identifiers import id_candidates, identifiers  # noqa: E402
from reader_packets import candidates  # noqa: E402
from validation_build import call_texts, lid  # noqa: E402
from memory_versions import nonblank  # noqa: E402
from eval_fetch import sectioned  # noqa: E402

SEED = 20261201
ROLL = {"K1": "same", "K2": "same", "K3": "same", "K4": "same", "K5": "same", "K6": "same", "U1": "updated",
        "C1": "changed", "C2": "changed", "G1": "gone", "X1": "not judged", "X2": "not judged"}


def load(path):
    return {o["item_id"]: o for o in map(json.loads, open(path))} if os.path.exists(path) else {}


def main(d, page):
    rng = random.Random(SEED)
    vd = os.path.join(d, "validation")
    key = {k["vid"]: k for k in json.load(open(os.path.join(vd, "key.json")))}
    raters = [load(os.path.join(vd, "raters", f"{r}.jsonl")) for r in ("opus", "codex", "agy")]
    nat = sorted(v for v, k in key.items() if k["src"] != "challenge")
    rand25 = rng.sample(nat, 25)
    rules = [v for v in nat if key[v]["has_rule_screen"] and v not in rand25]
    split = [v for v in rules if len({ROLL.get(r.get(v, {}).get("outcome"), "?") for r in raters}) > 1]
    agree = [v for v in rules if v not in split]
    rng.shuffle(split); rng.shuffle(agree)
    rule15 = (split + agree)[:15]
    audit = [json.loads(l) for l in open(os.path.join(d, "sample", "audit_reader.jsonl"))]
    aud = {a["id"]: a for a in map(json.loads, open(os.path.join(d, "sample", "audit_items.jsonl")))}
    flagged = [a["item_id"] for a in audit if a.get("audit") == "changed"]
    approved = [a["item_id"] for a in audit if a.get("audit") == "same" and aud[a["item_id"]]["sub"] == "K1_random"]
    f5 = rng.sample(flagged, min(5, len(flagged)))
    # if the reader flagged fewer than 5, the rest of those slots go to approved risk-stratum lines
    risk_ok = [a["item_id"] for a in audit if a.get("audit") == "same" and aud[a["item_id"]]["sub"] == "K1_risk"]
    f5 += rng.sample(risk_ok, 5 - len(f5))
    a5 = rng.sample(approved, 5)
    picks = [("random_natural", v) for v in rand25] + [("rule_case", v) for v in rule15] + \
            [("audit_flagged_or_risk_approved", a) for a in f5] + [("audit_approved", a) for a in a5]
    rng.shuffle(picks)
    need = {key[v]["call_id"] for s, v in picks if not s.startswith("audit")} | \
           {aud[a]["call_id"] for s, a in picks if s.startswith("audit")}
    texts = call_texts(d, need)
    os.makedirs(os.path.join(page, "items"), exist_ok=True)
    hkey, ids = [], []
    for i, (stratum, src) in enumerate(picks):
        hid = f"H{i + 1:02d}"
        if stratum.startswith("audit"):
            a = aud[src]
            t = texts[a["call_id"]]
            old, new = sectioned(nonblank(t["old"])), sectioned(nonblank(t["new"]))
            pos, line, agent, created = a["pos"], a["text"], a["agent"], t["created_at"]
            extra = {"audit": True, "audit_pos": a["new_pos"]}
        else:
            k = key[src]
            new = [[int(x.split("] ", 1)[0][1:]), x.split("] ", 1)[1].rstrip("\n")]
                   for x in open(os.path.join(vd, "rater", "newmem", f"{src}.txt"))]
            new = sectioned([x[1] for x in new])  # same lines the raters saw, challenge edits included
            t = texts[k["call_id"]]
            old = sectioned(nonblank(t["old"]))
            pos, line, agent, created = k["pos"], old[k["pos"]][1], k["agent"], t["created_at"]
            extra = {"audit": False}
        cand, shared = candidates(line, new)
        idc, _ = id_candidates(line, [(x[0], x[1]) for x in new], k=24)
        item = {"item_id": hid, "line": line, "section": old[pos][2], "before": [x[1] for x in old[max(0, pos - 3):pos]],
                "after": [x[1] for x in old[pos + 1:pos + 4]], "new": [[x[0], x[1], x[3]] for x in new],
                "candidates": cand, "id_candidates": idc, "shared_ids": shared, "line_ids": sorted(identifiers(line)),
                "agent": agent, "role": role_at(agent, created), **extra}
        json.dump(item, open(os.path.join(page, "items", f"{hid}.json"), "w"))
        ids.append(hid)
        hkey.append({"hid": hid, "stratum": stratum, "source": src})
    json.dump(ids, open(os.path.join(page, "human_items.json"), "w"))
    json.dump(hkey, open(os.path.join(vd, "human_key.json"), "w"), indent=1)
    print(collections.Counter(s for s, _ in picks), "rule cases with rater disagreement", len(split))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
