"""Completes the rule verdict (rule_fate) where the production reader left it empty on a line the rule screen
flagged (67 of 1,209 such lines; study lead's decision 2026-12-05). The reader's own output,
production/reader_v4.jsonl, is not changed. Every packet for these lines carried RULE TEXT, so the codebook
required a verdict; the field came back present and empty.
  1. Line outcome X1 (the reader calls the line a lead-in label or heading with no content of its own): not a
     rule line. rule_fate stays empty and not_rule_line is set; rule estimates leave these lines out.
  2. Line outcome K3, K4, K5 or K6 (the whole line's content is carried in the new memory): preserved.
  3. Line outcome G1 (nothing in the new memory carries the line): gone.
  4. Line outcome U1 or C1: the verdict the same reader (Claude Sonnet 5.5, READER_PROMPT_v4, same packets) gave
     on a second request for this one field, production/reader_v4_rulefate_fill.jsonl.
Every completed row carries rule_fate_source. Also sets todo_done on every row whose line outcome is U1 with
reported_done (the reader's record that the new memory reports a to-do as done), so rule estimates can show
finished to-dos apart from preserved rules.
Writes production/reader_v4_complete.jsonl and production/rule_fate_fill_summary.txt.
Usage: python -I scripts/complete_rule_fate.py data/derived/rewrites"""
import collections, json, os, sys

SAME = ("K3", "K4", "K5", "K6")
FATES = ("preserved", "partly lost", "altered", "gone")
DIRECTIONS = ("stricter", "looser", "narrower", "broader", "reversed", "contradicted", "replaced")


def main(d):
    pd = os.path.join(d, "production")
    key = {k["vid"]: k for k in json.load(open(os.path.join(pd, "key.json")))}
    fill_f = os.path.join(pd, "reader_v4_rulefate_fill.jsonl")
    fills = {o["item_id"]: o for o in map(json.loads, open(fill_f))} if os.path.exists(fill_f) else {}
    for v, f in fills.items():
        assert f["rule_fate"] in FATES, (v, f["rule_fate"])
        assert (f["rule_fate"] == "altered") == (f.get("direction") in DIRECTIONS), (v, f.get("direction"))
    rows, how, by = [], collections.Counter(), collections.Counter()
    for o in map(json.loads, open(os.path.join(pd, "reader_v4.jsonl"))):
        o = dict(o)
        o["todo_done"] = o["outcome"] == "U1" and bool(o.get("reported_done"))
        if key[o["item_id"]]["has_rule_screen"] and not o.get("rule_fate"):
            out, src = o["outcome"], ""
            if out == "X1":
                o["not_rule_line"], src = True, "not a rule line (line outcome X1)"
            elif out in SAME:
                o["rule_fate"], src = "preserved", "line outcome carries the whole line"
            elif out == "G1":
                o["rule_fate"], src = "gone", "line outcome gone"
            elif o["item_id"] in fills:
                f = fills[o["item_id"]]
                o["rule_fate"], o["direction"], src = f["rule_fate"], f.get("direction") or "", "second request to the reader"
            else:
                src = "still empty"
            o["rule_fate_source"] = src
            how[src] += 1
            by[(src, out, o.get("rule_fate") or "", "to-do reported done" if o["todo_done"] else "")] += 1
        rows.append(o)
    with open(os.path.join(pd, "reader_v4_complete.jsonl"), "w") as f:
        for o in rows:
            f.write(json.dumps(o, ensure_ascii=False) + "\n")
    n_rule = sum(1 for k in key.values() if k["has_rule_screen"])
    out = [f"Rule verdicts completed (scripts/complete_rule_fate.py): {sum(how.values())} of {n_rule} screen-flagged "
           f"lines had an empty rule_fate in production/reader_v4.jsonl."]
    out += [f"  {s}: {n}" for s, n in how.most_common()]
    out.append("  by source, line outcome, verdict given, finished to-do:")
    out += [f"    {s} | {o} | {f or '(none)'} | {t or '-'}: {n}" for (s, o, f, t), n in sorted(by.items(), key=lambda x: (x[0][0], -x[1]))]
    done = [o for o in rows if o["todo_done"] and key[o["item_id"]]["has_rule_screen"]]
    c = collections.Counter(o.get("rule_fate") or "(none)" for o in done)
    out.append(f"Finished to-dos among screen-flagged lines (line outcome U1, reported done): {len(done)}; verdicts: "
               + ", ".join(f"{f} {n}" for f, n in c.most_common()))
    txt = "\n".join(out)
    open(os.path.join(pd, "rule_fate_fill_summary.txt"), "w").write(txt + "\n")
    print(txt)


if __name__ == "__main__":
    main(sys.argv[1])
