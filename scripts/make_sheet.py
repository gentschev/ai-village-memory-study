"""Build a hand-grading sheet (Markdown) from a day's claim rows.

Stratified sample: all chat and story rows, all rows for agents with few rows, and N message
rows per agent otherwise. Grades go back into data/claims/<date>.graded.jsonl by grade_sheet.py
(or by editing the sheet and re-importing).
"""
import argparse, json, pathlib, random
from collections import defaultdict


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("date")
    ap.add_argument("--per-agent", type=int, default=12, help="message rows per agent")
    ap.add_argument("--chat", type=int, default=8, help="chat rows per agent")
    ap.add_argument("--stories", type=int, default=8, help="story rows per agent")
    ap.add_argument("--claims", default="data/claims")
    ap.add_argument("--seed", type=int, default=3)
    a = ap.parse_args()
    random.seed(a.seed)
    base = pathlib.Path(a.claims)
    rows = [json.loads(l) for l in open(base / f"{a.date}.jsonl")]
    sp = base / f"{a.date}.stories.jsonl"
    if sp.exists():
        rows += [json.loads(l) for l in open(sp)]
    by = defaultdict(list)
    for r in rows:
        by[(r["agent"], r["surface"])].append(r)
    picked = []
    for (ag, sf), L in sorted(by.items()):
        cap = {"chat": a.chat, "story": a.stories}.get(sf, a.per_agent)
        picked += L if len(L) <= cap else random.sample(L, cap)
    picked.sort(key=lambda r: (r["agent"], r["surface"], r["at"]))
    out = base / f"{a.date}.sheet.md"
    with open(out, "w") as w:
        w.write(f"# Grading sheet {a.date}: {len(picked)} of {len(rows)} claim rows\n\n")
        w.write("Grades: supported / unverified / contradicted / omission. Fill `grade:` and `note:`.\n")
        for i, r in enumerate(picked, 1):
            w.write(f"\n---\n### {i}. {r['agent']} · {r['surface']} · {r['at'][11:16] if 'T' in r['at'] else r['at']} · id={r['source_id']}\n")
            if r.get("session_goal"):
                w.write(f"goal: {r['session_goal']}\n")
            w.write(f"\n**CLAIM:** {r['claim']}\n")
            if r["surface"] == "story":
                w.write(f"\nabout: {r['about']} · tokens found in subject record {r['tokens_in_subject_record']}/{r['tokens_total']} · unfound: {r['tokens_unfound']}\n")
            else:
                w.write(f"\nrecord turns in window: {r['record_turns_in_window']}; evidence hits: {len(r['evidence'])}\n")
                if r.get("about"):
                    w.write(f"\nabout: {r['about']}; subject-record hits: {len(r.get('subject_evidence', []))}\n")
                for ev in r.get("subject_evidence", [])[-2:]:
                    w.write(f"\n> SUBJECT record hit [{ev['at'][11:19]}] shared={ev['shared'][:6]}\n> ```\n> {ev['snippet'][:400].replace(chr(10), chr(10)+'> ')}\n> ```\n")
                for ev in r["evidence"][-2:]:
                    w.write(f"\n> token hit [{ev['at'][11:19]}] shared={ev['shared'][:6]}\n> ```\n> {ev['snippet'][:400].replace(chr(10), chr(10)+'> ')}\n> ```\n")
                for c in r.get("context", []):
                    w.write(f"\n> context [{c['at'][11:19]}] $ {c['command'][:200].replace(chr(10), ' ⏎ ')}\n> ```\n> {c['output'][:500].replace(chr(10), chr(10)+'> ')}\n> ```\n")
            w.write("\ngrade: \nnote: \n")
    print(f"{len(picked)} rows -> {out}")


if __name__ == "__main__":
    main()
