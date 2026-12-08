"""Ranked "likely new line" matches for the human memory-check page (added 2026-11-29, after the study lead found
the shared-character chips poor). Replaces reader_packets.candidates() on the page only; reader and rater packets
are unchanged.

For an old line, every new-memory line gets a score from four signals, each scaled 0..1 within the memory:
  words   BM25 over lowercase word tokens, IDF from the new memory (rare shared words count more)
  chars   cosine of character-trigram counts (catches rewording, punctuation and spacing changes)
  ids     shared identifiers (identifiers.identifiers: paths, issue numbers, hashes), weighted by rarity
  place   where the line's context went: new positions of the old neighbors within 4 lines that survive word
          for word (closer neighbors and closer new lines score higher), plus lines inside the new section whose
          heading matches the old section heading
Score = weighted sum. Weights are tuned on validation and reserve natural items outside the human 50, against
the new lines the reference raters chose (rater majority, outcomes other than gone or not judged), and tested on
the human 50's natural items.
Usage: python -I scripts/match_rank.py data/derived/rewrites eval"""
import collections, itertools, json, math, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from identifiers import identifiers  # noqa: E402
from eval_fetch import sectioned  # noqa: E402

WORD = re.compile(r"[a-z0-9]+(?:[._/-][a-z0-9]+)*")
W = {"words": 1.0, "chars": 0.6, "ids": 0.6, "place": 0.5}


def norm(t):
    return " ".join(t.lower().split()).strip("-*#>•· ")


def toks(t):
    return [w for w in WORD.findall(t.lower()) if len(w) > 1]


def tri(t):
    s = " " + " ".join(t.lower().split()) + " "
    return collections.Counter(s[i:i + 3] for i in range(len(s) - 2))


def scale(xs):
    m = max(xs) if xs else 0
    return [x / m if m > 0 else 0.0 for x in xs]


def signals(old, i, new):
    """old, new: lists of [pos, text, section, is_heading] (eval_fetch.sectioned). Returns dict of lists."""
    line = old[i][1]
    nt = [x[1] for x in new]
    # words: BM25
    docs = [toks(t) for t in nt]
    df = collections.Counter(w for d in docs for w in set(d))
    N = len(docs)
    avg = sum(len(d) for d in docs) / max(N, 1)
    q = set(toks(line))
    words = []
    for d in docs:
        tf = collections.Counter(d)
        s = 0.0
        for w in q:
            if tf[w]:
                idf = math.log(1 + (N - df[w] + 0.5) / (df[w] + 0.5))
                s += idf * tf[w] * 2.2 / (tf[w] + 1.2 * (0.25 + 0.75 * len(d) / max(avg, 1)))
        words.append(s)
    # chars: trigram cosine
    qt = tri(line)
    qn = math.sqrt(sum(v * v for v in qt.values())) or 1
    chars = []
    for t in nt:
        ct = tri(t)
        dot = sum(v * ct[k] for k, v in qt.items() if k in ct)
        chars.append(dot / (qn * (math.sqrt(sum(v * v for v in ct.values())) or 1)))
    # ids
    want = identifiers(line)
    sets = [identifiers(t) & want for t in nt] if want else [set()] * N
    idf_ = {k: sum(1 for s in sets if k in s) for k in want}
    ids = [sum(1 / idf_[k] for k in s) for s in sets]
    # place: surviving neighbors and section heading
    pos_of = collections.defaultdict(list)
    for x in new:
        pos_of[norm(x[1])].append(x[0])
    place = [0.0] * N
    for off in range(-4, 5):
        if off == 0 or not 0 <= i + off < len(old):
            continue
        k = norm(old[i + off][1])
        if len(k) < 12 or len(pos_of.get(k, [])) != 1:
            continue
        a = pos_of[k][0]
        for j in range(max(0, a - 6), min(N, a + 7)):
            want_j = a - off  # where the line would sit if order were kept
            place[j] = max(place[j], math.exp(-abs(j - want_j) / 2) / (1 + 0.25 * abs(off)))
    sec = norm(old[i][2])
    if sec:
        for j, x in enumerate(new):
            if norm(x[2]) == sec:
                place[j] = max(place[j], 0.35)
    return {"words": scale(words), "chars": scale(chars), "ids": scale(ids), "place": place}


def rank(old, i, new, w=None, k=None):
    w = w or W
    s = signals(old, i, new)
    sc = [sum(w[n] * s[n][j] for n in w) for j in range(len(new))]
    order = sorted(range(len(new)), key=lambda j: -sc[j])
    return [(new[j][0], round(sc[j], 3)) for j in order[:k]]


def load_item(rd, vid):
    rd_new = [l.rstrip("\n").split("] ", 1)[1] if "] " in l else "" for l in open(os.path.join(rd, "newmem", f"{vid}.txt"))]
    rd_old = [l.rstrip("\n").split("] ", 1)[1] if "] " in l else "" for l in open(os.path.join(rd, "oldmem", f"{vid}.txt"))]
    return sectioned(rd_old), sectioned(rd_new)


def targets(rows_path):
    out = {}
    for r in json.load(open(rows_path)):
        if r["src"] == "challenge" or r.get("majr") in (None, "gone", "not judged"):
            continue
        out[r["vid"]] = r
    return out


def evaluate(d):
    from validation_score import ROLL
    vd = os.path.join(d, "validation")
    hkey = {h["source"] for h in json.load(open(os.path.join(vd, "human_key.json")))}
    sets = []
    for sub, rows in (("validation", "scored_rows_sonnet_v4.json"), ("validation/reserve", "scored_rows_sonnet_v4.json")):
        base = os.path.join(d, sub)
        lab = {}
        for r_ in ("opus", "codex", "agy"):
            p = os.path.join(base, "raters", f"{r_}.jsonl")
            lab[r_] = {o["item_id"]: o for o in map(json.loads, open(p))} if os.path.exists(p) else {}
        key = {k["vid"]: k for k in json.load(open(os.path.join(base, "key.json")))}
        for vid, r in targets(os.path.join(base, rows)).items():
            tgt = set()
            for r_ in lab:
                o = lab[r_].get(vid)
                if o and ROLL.get(o["outcome"]) == r["majr"]:
                    tgt |= set(o.get("new_pos") or [])
            if not tgt:
                continue
            old, new = load_item(os.path.join(base, "rater"), vid)
            sets.append({"vid": vid, "test": vid in hkey, "old": old, "new": new, "i": key[vid]["pos"], "tgt": tgt})
    print(f"items with rater target lines: {len(sets)} (test, in human 50: {sum(s['test'] for s in sets)})")
    for s in sets:
        s["sig"] = signals(s["old"], s["i"], s["new"])

    def hits(w, items, ks=(1, 3, 5, 10)):
        res = collections.Counter()
        for s in items:
            sc = [sum(w[n] * s["sig"][n][j] for n in w) for j in range(len(s["new"]))]
            order = [s["new"][j][0] for j in sorted(range(len(s["new"])), key=lambda j: -sc[j])]
            for k in ks:
                res[k] += bool(set(order[:k]) & s["tgt"])
        return {k: res[k] / len(items) for k in ks}

    tune = [s for s in sets if not s["test"]]
    test = [s for s in sets if s["test"]]
    base = {"chars": 1.0, "words": 0, "ids": 0, "place": 0}
    grid = [dict(zip(("words", "chars", "ids", "place"), v)) for v in
            itertools.product((0, 0.5, 1.0), (0, 0.3, 0.6, 1.0), (0, 0.3, 0.6), (0, 0.25, 0.5, 1.0))]
    best = max((g for g in grid if any(g.values())), key=lambda g: (hits(g, tune)[3], hits(g, tune)[1]))
    import difflib
    for name, items in (("tune", tune), ("test", test)):
        res = collections.Counter()
        for s in items:
            q = s["old"][s["i"]][1].lower()
            order = [p for _, p in sorted(((difflib.SequenceMatcher(None, q, x[1].lower(), autojunk=False).ratio(), x[0])
                                           for x in s["new"]), reverse=True)]
            for k in (1, 3, 5, 10):
                res[k] += bool(set(order[:k]) & s["tgt"])
        print(f"old page ranking (difflib shared characters), {name}: " + fmt({k: res[k] / len(items) for k in (1, 3, 5, 10)}))
    for name, w in (("trigram only (close to the old shared-character ranking)", base), ("words only", {"words": 1, "chars": 0, "ids": 0, "place": 0}),
                    ("default weights", W), ("tuned weights " + json.dumps(best), best)):
        print(f"{name}: tune {fmt(hits(w, tune))}; test {fmt(hits(w, test))}")
    json.dump(best, open(os.path.join(vd, "match_rank_weights.json"), "w"))


def fmt(h):
    return ", ".join(f"top{k} {v:.0%}" for k, v in h.items())


if __name__ == "__main__":
    if sys.argv[2] == "eval":
        evaluate(sys.argv[1])
