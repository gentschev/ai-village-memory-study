"""Pilot sample for reading memory text (approved by Greg 2026-11-25): GPT-5.5 and Claude Opus 4.7,
2026-11-04 to 2026-11-10. Per agent: the last version saved on 11-04, 11-05, 11-06; the first and last on
11-09; the last on 11-10; plus the version with the lowest ordered line retention on 11-09 and the version
just before it. Sample chosen by date and line retention only, before any text was read.

Usage: python -I scripts/pilot_memory_extract.py data/derived/memory_versions.csv <agent_memories.jsonl> <out_dir>
"""
import json, pathlib, sys
import pandas as pd

AGENTS = ["GPT-5.5", "Claude Opus 4.7"]


def main(mv_path, mem_path, out):
    o = pathlib.Path(out); o.mkdir(parents=True, exist_ok=True)
    mv = pd.read_csv(mv_path, usecols=["agent_name", "id", "created_at", "pt_date", "chars", "lcs_kept"])
    mv = mv[mv.agent_name.isin(AGENTS) & (mv.pt_date >= "2026-11-03") & (mv.pt_date <= "2026-11-10")]
    mv = mv.sort_values("created_at").reset_index(drop=True)
    pick = []
    for ag, g in mv.groupby("agent_name"):
        g = g.reset_index(drop=True)
        for d in ["2026-11-04", "2026-11-05", "2026-11-06", "2026-11-10"]:
            x = g[g.pt_date == d]
            if len(x): pick.append((ag, x.iloc[-1].id, f"last of {d}"))
        x = g[g.pt_date == "2026-11-09"]
        if len(x):
            pick.append((ag, x.iloc[0].id, "first of 2026-11-09"))
            pick.append((ag, x.iloc[-1].id, "last of 2026-11-09"))
            lo = x.lcs_kept.idxmin()
            pick.append((ag, g.loc[lo].id, f"lowest line retention on 2026-11-09 ({g.loc[lo].lcs_kept:.2f})"))
            if lo > 0: pick.append((ag, g.loc[lo - 1].id, "version just before the lowest-retention one"))
    seen, rows = set(), []
    for ag, i, why in pick:
        if i in seen:
            rows[[r["id"] for r in rows].index(i)]["why"] += "; " + why; continue
        seen.add(i); rows.append({"agent": ag, "id": i, "why": why})
    want = {r["id"] for r in rows}
    content = {}
    for l in open(mem_path):
        r = json.loads(l)
        if r["id"] in want: content[r["id"]] = r
    meta = mv.set_index("id")
    for r in rows:
        c = content[r["id"]]
        r.update(created_at=c["created_at"], chars=len(c["content"]))
        fn = f'{r["agent"].replace(" ", "_")}_{c["created_at"][:19].replace(":", "").replace(" ", "T")}.txt'
        r["file"] = fn
        (o / fn).write_text(c["content"])
    rows.sort(key=lambda r: (r["agent"], r["created_at"]))
    (o / "sample.json").write_text(json.dumps(rows, indent=1))
    for r in rows: print(r["agent"], r["created_at"][:19], r["chars"], r["why"], r["file"])


if __name__ == "__main__":
    main(*sys.argv[1:4])
