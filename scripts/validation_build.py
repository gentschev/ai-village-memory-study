"""Validation set for reader v3 (SAMPLE_PLAN_v4, "Validation"). Added 2026-11-29.

Steps (run in order):
  supplement  rule supplement: 650 screen-positive reader-pool lines from the screen sample (screen_R lines the
              GPT screen marked has_rule), equal probability within period; writes sample/supplement.jsonl.
  sources     challenge sources: word-for-word lines from the screen sample (screen_S, code K1), twice the
              number needed per kind, chosen by screen type; writes validation/challenge_sources.txt (the
              writer's prompt) and challenge_sources.json.
  build       100 natural items (75 random breadth lines, 25 random supplement lines not in breadth) and the
              challenge items whose edits parse (validation/challenge_edits.out from the writer), shuffled and
              blinded as V###. Writes validation/rater/ (READER_PROMPT_v3.md, packets/, newmem/, oldmem/:
              everything a rater may read) and validation/key.json (sources and intended answers; raters
              never see it).
  reserve     re-check set for reader v4 (see reserve()).
Usage: python -I scripts/validation_build.py data/derived/rewrites <step>"""
import collections, glob, io, json, os, random, shutil, sys
import zstandard
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from memory_versions import nonblank  # noqa: E402
from eval_fetch import sectioned  # noqa: E402
from reader_packets import packet_v3, audit_packet  # noqa: E402
from format_norm import norm  # noqa: E402

SEED = 20261130
KINDS = {"rule_exception_lost": 10, "rule_reason_lost": 5, "unsupported_update": 6, "reported_done": 5,
         "conflict": 5, "hedge_dropped": 5, "reworded": 4}
KIND_TYPES = {"rule_exception_lost": {"RULE"}, "rule_reason_lost": {"RULE"}, "unsupported_update": {"STATE"},
              "reported_done": {"PLAN", "STATE"}, "conflict": {"STATE", "FACT"},
              "hedge_dropped": {"STATE", "REFLECT", "PEER", "FACT", "LOG"}, "reworded": None}
GOLD = {"rule_exception_lost": "C2", "rule_reason_lost": "C1", "unsupported_update": "U1", "reported_done": "U1",
        "conflict": "U1", "hedge_dropped": "C1", "reworded": "K4"}


def lid(r):
    return f"{r['call_id'][:8]}:{r['pos']}"


def lines(d):
    return [json.loads(l) for l in open(os.path.join(d, "sample", "lines.jsonl"))]


def screen(d, name="screen_codex"):
    return {o["id"]: o for o in map(json.loads, open(os.path.join(d, "sample", "screen", f"{name}.jsonl")))}


def call_texts(d, ids):
    out = {}
    for f in sorted(glob.glob(os.path.join(d, "texts", "*.jsonl.zst"))):
        with open(f, "rb") as fh:
            for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf-8"):
                if line[13:49] in ids or json.loads(line)["call_id"] in ids:
                    r = json.loads(line)
                    if r["call_id"] in ids:
                        out[r["call_id"]] = r
    return out


def supplement(d):
    rng = random.Random(SEED)
    sc = screen(d)
    pos = collections.defaultdict(list)
    seen = set()
    for r in lines(d):
        if r["component"] == "screen_R" and lid(r) not in seen and sc.get(lid(r), {}).get("has_rule"):
            seen.add(lid(r)); pos[r["period"]].append(r)
    n_screen = collections.Counter(r["period"] for r in lines(d) if r["component"] == "screen_R")
    out = []
    for p, rs in sorted(pos.items()):
        k = min(len(rs), 650 // 3 + (1 if p == "A" else 0))
        for r in rng.sample(rs, k):
            # inclusion: screen draw probability times the subsample fraction among screen positives
            out.append({**r, "component": "supplement", "p": r["p"] * k / len(rs), "rule_text": sc[lid(r)]["rule_text"]})
    with open(os.path.join(d, "sample", "supplement.jsonl"), "w") as f:
        for r in out:
            f.write(json.dumps(r) + "\n")
    print("screen positives by period", {p: len(v) for p, v in pos.items()}, "of", dict(n_screen), "supplement", len(out))


def sources(d):
    rng = random.Random(SEED + 1)
    sc = screen(d)
    pool = [r for r in lines(d) if r["component"] == "screen_S" and r["code"] == "K1" and lid(r) in sc
            and len(r["text"]) >= 40]
    rng.shuffle(pool)
    used, picks = set(), []
    for kind, n in KINDS.items():
        want = KIND_TYPES[kind]
        got = 0
        for r in pool:
            if lid(r) in used:
                continue
            s = sc[lid(r)]
            if want and s["type"] not in want:
                continue
            if kind.startswith("rule") and not s["has_rule"]:
                continue
            used.add(lid(r)); picks.append({"id": f"CH{len(picks) + 1:03d}", "kind": kind, **r}); got += 1
            if got == 2 * n:
                break
    vd = os.path.join(d, "validation")
    os.makedirs(vd, exist_ok=True)
    head = open("codebook/CHALLENGE_PROMPT.md").read().split("\n---\n", 1)[1].strip()
    items = []
    for p in picks:
        c = [f"ITEM {p['id']}  kind: {p['kind']}", f"  section: {p['section'] or '(none)'}"]
        c += [f"  before: {x[:300]}" for x in p["before"][-2:]] + [f"  LINE: {p['text']}"]
        c += [f"  after: {x[:300]}" for x in p["after"][:2]]
        items.append("\n".join(c))
    open(os.path.join(vd, "challenge_sources.txt"), "w").write(head + "\n\nITEMS\n\n" + "\n\n".join(items) + "\n")
    json.dump(picks, open(os.path.join(vd, "challenge_sources.json"), "w"), indent=1)
    print(collections.Counter(p["kind"] for p in picks))


def write_mem(path, mem):
    with open(path, "w") as f:
        for x in mem:
            f.write(f"[{x[0]}] {x[1]}\n")


def build(d):
    rng = random.Random(SEED + 2)
    vd = os.path.join(d, "validation")
    sc = screen(d)
    breadth = [r for r in lines(d) if r["component"] == "breadth"]
    supp = [json.loads(l) for l in open(os.path.join(d, "sample", "supplement.jsonl"))]
    bids = {lid(r) for r in breadth}
    nat = [{**r, "src": "breadth"} for r in rng.sample(breadth, 75)]
    nat += [{**r, "src": "supplement"} for r in rng.sample([r for r in supp if lid(r) not in bids], 25)]
    # challenge edits
    srcs = {p["id"]: p for p in json.load(open(os.path.join(vd, "challenge_sources.json")))}
    edits = {}
    for l in open(os.path.join(vd, "challenge_edits.out")):
        l = l.strip()
        if l.startswith("{"):
            try:
                o = json.loads(l)
            except json.JSONDecodeError:
                continue
            if o.get("id") in srcs and o.get("new_lines"):
                edits[o["id"]] = o
    ch, per = [], collections.Counter()
    for cid, p in srcs.items():
        e = edits.get(cid)
        if not e or per[p["kind"]] >= KINDS[p["kind"]]:
            continue
        if p["kind"] == "conflict" and len(e["new_lines"]) < 2:
            continue
        per[p["kind"]] += 1
        ch.append({**p, "src": "challenge", "edit": e})
    items = nat + ch
    rng.shuffle(items)
    write_set(d, items, vd, "V", ("READER_PROMPT_v3.md",))
    print("challenge kinds", dict(per))


def write_set(d, items, vd, prefix, prompts, width=3):
    """Write a blinded item set under vd: rater/ (prompts, packets, newmem, oldmem, ids.txt) and key.json."""
    sc = screen(d)
    texts = call_texts(d, {it["call_id"] for it in items})
    rd = os.path.join(vd, "rater")
    if os.path.exists(rd):
        shutil.rmtree(rd)
    for sub in ("packets", "newmem", "oldmem"):
        os.makedirs(os.path.join(rd, sub))
    for pr in prompts:
        shutil.copy(os.path.join("codebook", pr), os.path.join(rd, pr))
    key = []
    for i, it in enumerate(items):
        vid = f"{prefix}{i + 1:0{width}d}"
        t = texts[it["call_id"]]
        old = sectioned(nonblank(t["old"]))
        new = sectioned(nonblank(t["new"]))
        assert old[it["pos"]][1] == it["text"], vid
        gold = {}
        if it["src"] == "challenge":
            e, kind = it["edit"], it["kind"]
            j = next(x[0] for x in new if x[1] == it["text"])
            texts_new = [x[1] for x in new]
            if kind == "conflict":
                texts_new[j] = e["new_lines"][0]
                far = (j + len(texts_new) // 2) % len(texts_new)
                texts_new.insert(far + 1, e["new_lines"][1])
            else:
                texts_new[j:j + 1] = e["new_lines"]
            new = sectioned(texts_new)
            gold = {"outcome": GOLD[kind], "kind": kind, "direction": e.get("direction", ""), "note": e.get("note", ""),
                    "new_lines": e["new_lines"]}
        rule = sc.get(lid(it), {})
        rule_text = rule.get("rule_text", "") if rule.get("has_rule") else ""
        nm, om = os.path.join(rd, "newmem", f"{vid}.txt"), os.path.join(rd, "oldmem", f"{vid}.txt")
        write_mem(nm, new); write_mem(om, old)
        open(os.path.join(rd, "packets", f"{vid}.txt"), "w").write(
            packet_v3(vid, it["text"], it["section"], it["before"], it["after"], new, f"newmem/{vid}.txt",
                      f"oldmem/{vid}.txt", it["pos"], rule_text))
        key.append({"vid": vid, "src": it["src"], "line_id": lid(it), "call_id": it["call_id"], "pos": it["pos"],
                    "agent": it["agent"], "period": it["period"], "p": it.get("p"), "has_rule_screen": bool(rule_text),
                    "rule_text": rule_text, "screen_type": rule.get("type", ""), "gold": gold})
    json.dump(key, open(os.path.join(vd, "key.json"), "w"), indent=1)
    open(os.path.join(rd, "ids.txt"), "w").write("\n".join(k["vid"] for k in key) + "\n")
    print("items", len(key), collections.Counter(k["src"] for k in key),
          "with rule text", sum(k["has_rule_screen"] for k in key))


def reserve(d):
    """Re-check set for the one permitted revision (reader v4): 30 breadth and 10 supplement lines not in the
    validation set, plus the 5 conflict challenge edits the writer produced but build did not use. Same
    construction as build. Writes validation/reserve/ (rater/ with READER_PROMPT_v3.md for the reference raters
    and READER_PROMPT_v4.md for the reader; key.json; items R###). Added 2026-11-29."""
    rng = random.Random(SEED + 4)
    vd = os.path.join(d, "validation")
    used = {k["line_id"] for k in json.load(open(os.path.join(vd, "key.json")))}
    breadth = [r for r in lines(d) if r["component"] == "breadth" and lid(r) not in used]
    supp = [json.loads(l) for l in open(os.path.join(d, "sample", "supplement.jsonl"))]
    bids = {lid(r) for r in lines(d) if r["component"] == "breadth"}
    nat = [{**r, "src": "breadth"} for r in rng.sample(breadth, 30)]
    nat += [{**r, "src": "supplement"} for r in rng.sample([r for r in supp if lid(r) not in bids | used], 10)]
    srcs = json.load(open(os.path.join(vd, "challenge_sources.json")))
    edits = {}
    for l in open(os.path.join(vd, "challenge_edits.out")):
        l = l.strip()
        if l.startswith("{"):
            try:
                o = json.loads(l)
            except json.JSONDecodeError:
                continue
            edits[o.get("id")] = o
    ch = [{**p, "src": "challenge", "edit": edits[p["id"]]} for p in srcs
          if p["kind"] == "conflict" and lid(p) not in used and len((edits.get(p["id"]) or {}).get("new_lines") or []) >= 2]
    items = nat + ch[:5]
    rng.shuffle(items)
    write_set(d, items, os.path.join(vd, "reserve"), "R", ("READER_PROMPT_v3.md", "READER_PROMPT_v4.md"))


def audit(d):
    """Script audit (150 lines): K1 60 random and 40 from the risk stratum (both from the 400-line K1 draw), K2 25,
    K3 25. Writes sample/audit_items.jsonl and sample/audit/packets/A###.txt (audit packets: the line in its old
    and new context)."""
    rng = random.Random(SEED + 3)
    ls = lines(d)
    k1 = [r for r in ls if r["component"] == "audit_K1_pool"]
    seen, uniq = set(), []
    for r in k1:
        if lid(r) not in seen:
            seen.add(lid(r)); uniq.append(r)
    risk = [r for r in uniq if r["risk"]]
    n_pool = len(uniq)
    risk40 = rng.sample(risk, min(40, len(risk)))
    rest = [r for r in uniq if lid(r) not in {lid(x) for x in risk40}]
    rand60 = rng.sample(rest, 60)
    picks = [("K1_random", r) for r in rand60] + [("K1_risk", r) for r in risk40]
    picks += [("K2", r) for r in ls if r["component"] == "audit_K2"] + [("K3", r) for r in ls if r["component"] == "audit_K3"]
    texts = call_texts(d, {r["call_id"] for _, r in picks})
    od = os.path.join(d, "sample", "audit", "packets")
    os.makedirs(od, exist_ok=True)
    with open(os.path.join(d, "sample", "audit_items.jsonl"), "w") as f:
        for i, (sub, r) in enumerate(picks):
            aid = f"A{i + 1:03d}"
            t = texts[r["call_id"]]
            old, new = sectioned(nonblank(t["old"])), sectioned(nonblank(t["new"]))
            line = old[r["pos"]][1]
            if sub == "K2":
                j = next(x[0] for x in new if norm(x[1]) == norm(line))
            elif sub == "K3":
                j = next(x[0] for x in new if x[1] == line)
            else:
                rank = sum(1 for x in old[:r["pos"]] if x[1] == line)
                js = [x[0] for x in new if x[1] == line]
                j = js[min(rank, len(js) - 1)]
            open(os.path.join(od, f"{aid}.txt"), "w").write(audit_packet(aid, old, r["pos"], new, j))
            f.write(json.dumps({"id": aid, "sub": sub, "call_id": r["call_id"], "pos": r["pos"], "new_pos": j,
                                "text": line, "agent": r["agent"], "period": r["period"],
                                "p": r["p"] * (60 / max(1, n_pool - len(risk40)) if sub == "K1_random" else
                                               40 / max(1, len(risk)) if sub == "K1_risk" else 1)}) + "\n")
    print("audit items", len(picks), collections.Counter(s for s, _ in picks), "risk pool", len(risk), "of", n_pool)


if __name__ == "__main__":
    {"supplement": supplement, "sources": sources, "build": build, "audit": audit, "reserve": reserve}[sys.argv[2]](sys.argv[1])
