"""Memory-comparison reader: script stage and reader packets (added 2026-11-28; codebook
codebook/memory-comparison-v0.md, reader instructions codebook/READER_PROMPT.md).

For one old line of a rewrite:
1. Script stage (no model): K1 word for word and K3 duplicate removed by multiset count (the first n old copies
   of a text are K1 when the new memory holds n copies; later copies are K3); then K2 format only (equal after
   format_norm.norm); then X1 for pure separators and code fences. Headings and bold labels are NOT coded by the
   script: whether a heading has content of its own is a reader judgment (X1 stays a reader option).
2. Otherwise a reader packet: the old line with its section and 3 neighbors each side; candidate new lines with
   their section and one neighbor each side. Candidates = top K by character overlap (difflib ratio) plus every
   new line sharing an exact identifier (identifiers.py), shown in new-memory order so rank does not cue the
   reader. The full new memory is written beside the packet for the whole-memory check before G1.
Candidate recall on the 110 eval items with a gold line (11-28): char top 8 + identifiers 102/110, top 16
104/110, top 24 106/110 (96%), so K = 24. Embedding candidates are not used yet; see the codebook.

Usage (eval): python -I scripts/reader_packets.py data/derived/rewrites/eval dev
Writes eval/reader/: script_stage_<split>.json (item -> code), packets/E###.txt, newmem/E###.txt,
reader_items_<split>.txt."""
import csv, difflib, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from format_norm import norm  # noqa: E402
from identifiers import id_candidates  # noqa: E402

K = 24
CTX = 3
SEP = re.compile(r"^\s*(-{3,}|={3,}|\*{3,}|_{3,}|`{3,}.*)\s*$")


def script_stage(old, i, new):
    """old, new: lists of [pos, text, section, is_heading]. Returns a code or None."""
    t = old[i][1]
    n_new = sum(1 for x in new if x[1] == t)
    if n_new:
        rank = sum(1 for x in old[:i] if x[1] == t)
        return "K1" if rank < n_new else "K3"
    if norm(t) and any(norm(x[1]) == norm(t) for x in new):
        return "K2"
    if SEP.match(t) or not norm(t):
        return "X1"
    return None


def candidates(line, new, k=K):
    q = line.lower()
    sc = sorted(((difflib.SequenceMatcher(None, q, x[1].lower(), autojunk=False).ratio(), x[0]) for x in new),
                reverse=True)
    ch = [p for _, p in sc[:k]]
    idc, ids = id_candidates(line, [(x[0], x[1]) for x in new], k=k)
    return sorted(set(ch) | set(idc)), ids


def cut(s, n):
    return s if len(s) <= n else s[:n] + " …[cut]"


def packet(item_id, old_line, section, before, after, new, newmem_path):
    cand, ids = candidates(old_line, new)
    by = {x[0]: x for x in new}
    order = [x[0] for x in new]
    out = [f"ITEM {item_id}", "",
           f"OLD MEMORY — the line to judge, with its section heading and neighbors",
           f"Section: {section or '(no heading above this line)'}"]
    out += [f"    before: {cut(b, 400)}" for b in before]
    out += [f">>> LINE: {old_line}"]
    out += [f"    after: {cut(a, 400)}" for a in after]
    out += ["", f"CANDIDATE LINES FROM THE NEW MEMORY ({len(cand)} of {len(new)} lines; in memory order; "
            f"shared identifiers: {', '.join(ids) if ids else 'none'})"]
    for p in cand:
        j = order.index(p)
        out.append(f"[{p}] section: {by[p][2] or '(none)'}")
        if j > 0:
            out.append(f"    before [{order[j - 1]}]: {cut(by[order[j - 1]][1], 300)}")
        out.append(f"    LINE [{p}]: {cut(by[p][1], 3000)}")
        if j + 1 < len(order):
            out.append(f"    after [{order[j + 1]}]: {cut(by[order[j + 1]][1], 300)}")
    out += ["", f"FULL NEW MEMORY ({len(new)} lines, one per line as '[pos] text'): {newmem_path}",
            "Search it before choosing G1."]
    return "\n".join(out) + "\n"


def main(d, which):
    items = [json.loads(l) for l in open(os.path.join(d, "items.jsonl"))]
    split = {r["item_id"]: r for r in csv.DictReader(open(os.path.join(d, "split.csv")))}
    full = {}
    for l in open(os.path.join(d, "rewrites_full.jsonl")):
        r = json.loads(l)
        full[r["call_id"]] = r
    od = os.path.join(d, "reader")
    for sub in ("packets", "newmem"):
        os.makedirs(os.path.join(od, sub), exist_ok=True)
    stage, todo = {}, []
    for it in items:
        i = it["item_id"]
        if which != "all" and split[i]["split"] != which:
            continue
        old = full[it["call_id"]]["old"]
        new = it["new"]
        assert old[it["pos"]][1] == it["line"], i
        code = script_stage(old, it["pos"], new)
        if code:
            stage[i] = code
            continue
        nm = os.path.join(od, "newmem", f"{i}.txt")
        with open(nm, "w") as f:
            for x in new:
                f.write(f"[{x[0]}] {x[1]}\n")
        with open(os.path.join(od, "packets", f"{i}.txt"), "w") as f:
            f.write(packet(i, it["line"], it["section"], it["before"], it["after"], new, nm))
        todo.append(i)
    json.dump(stage, open(os.path.join(od, f"script_stage_{which}.json"), "w"), indent=1)
    open(os.path.join(od, f"reader_items_{which}.txt"), "w").write("\n".join(todo) + "\n")
    print("script-coded", len(stage), dict(sorted(__import__("collections").Counter(stage.values()).items())),
          "reader", len(todo))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "dev")


def packet_v3(item_id, old_line, section, before, after, new, newmem_path, oldmem_path, pos, rule_text=""):
    """Reader v3 packet (READER_PROMPT_v3.md): the v2 packet plus RULE TEXT (from the rule screen) and the full
    old memory file, for the K3 check and the support field."""
    p = packet(item_id, old_line, section, before, after, new, newmem_path)
    if rule_text:
        p = p.replace(f">>> LINE: {old_line}\n", f">>> LINE: {old_line}\nRULE TEXT (from a separate screen): {rule_text}\n", 1)
    return p + f"FULL OLD MEMORY (one per line as '[pos] text'; the judged line is [{pos}] there): {oldmem_path}\n"


def audit_packet(item_id, old, i, new, j):
    """Audit item: old line i was found word for word at new position j. Section and 3 neighbors on each side."""
    def ctx(mem, k):
        out = [f"Section: {mem[k][2] or '(no heading above this line)'}"]
        out += [f"    before [{x[0]}]: {cut(x[1], 400)}" for x in mem[max(0, k - 3):k]]
        out += [f">>> LINE [{mem[k][0]}]: {mem[k][1]}"]
        out += [f"    after [{x[0]}]: {cut(x[1], 400)}" for x in mem[k + 1:k + 4]]
        return out
    return "\n".join([f"AUDIT ITEM {item_id}", "", "OLD MEMORY"] + ctx(old, i) + ["", "NEW MEMORY (same words)"] +
                     ctx(new, j)) + "\n"
