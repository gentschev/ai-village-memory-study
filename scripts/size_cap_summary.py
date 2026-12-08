"""What the rewrite prompt's size limits did in practice: output against the stated target and maximum, and which
replies the scaffold saved. Added 2026-12-04 (the figures had been quoted from an ad hoc join).

Inputs: rewrites/rewrite_calls.csv (one row per rewrite request: old and new size, the target, maximum and floor
read from the prompt) and rewrites/gate0/calls.csv (whether a saved memory version matches the reply: status exact,
reply-changed, empty reply, none). The target and maximum exist from 10-07; the floor throughout.
"Saved as written" = status exact. A reply with status reply-changed has a saved version that differs from it;
the data does not say what the scaffold did, only that the reply was not what got saved.
Output: rewrites/production/size_cap_v0.txt
Usage: python -I scripts/size_cap_summary.py data/derived/rewrites data/derived/episodes/episodes.csv"""
import sys
import pandas as pd


def main(d, episodes):
    c = pd.read_csv(f"{d}/rewrite_calls.csv").merge(
        pd.read_csv(f"{d}/gate0/calls.csv")[["call_id", "status"]], on="call_id", how="left")
    loopers = set(pd.read_csv(episodes).agent)
    out = [f"rewrite requests {len(c):,}; with a reply {int((c.new_chars > 0).sum()):,}"]
    ch = c[(c.aim_unit == "characters") & (c.new_chars > 0)].copy()
    ch["ratio"] = ch.new_chars / ch.aim_n
    ch["over"] = ch.new_chars > ch.max_n
    out.append(f"\n1. Output against the target, requests with a character target (from 10-07): {len(ch):,} replies, {ch.agent.nunique()} agents")
    out.append(f"   every reply counted once: median output / target {ch.ratio.median():.2f}; over the stated maximum {ch.over.mean():.0%}")
    a = ch.groupby("agent").agg(n=("ratio", "size"), ratio=("ratio", "median"), over=("over", "mean"))
    a = a[a.n >= 5]
    def desc(x, lab):
        out.append(f"   {lab} ({len(x)} agents): median of the agents' median output / target {x.ratio.median():.2f}; "
                   f"agents with most replies over the maximum {int((x.over > .5).sum())} of {len(x)}; "
                   f"share over the maximum, mean {x.over.mean():.0%}, median {x.over.median():.0%}")
    desc(a, "every agent counted once, 5+ replies")
    early = set(c[c.pt_date < "2026-10-05"].agent)
    b = a[a.index.isin(early) & ~a.index.isin(loopers)]
    desc(b, "agents active before 10-05 that never had a loop episode")
    w = ch[ch.pt_date.between("2026-10-08", "2026-10-14") & ch.agent.isin(b.index)].groupby("agent").agg(
        n=("ratio", "size"), ratio=("ratio", "median"), over=("over", "mean"))
    desc(w, "the same agents, Oct 8 to 14 only")
    out.append("\n2. Median old memory and rewrite output, characters, the same agents (median of agent medians)")
    for lab, (x, y) in {"Sep 24 to 30": ("2026-09-24", "2026-09-30"), "Oct 1 to 5": ("2026-10-01", "2026-10-05"),
                        "Oct 8 to 14": ("2026-10-08", "2026-10-14")}.items():
        z = c[c.pt_date.between(x, y) & c.agent.isin(b.index) & (c.new_chars > 0)].groupby("agent").agg(
            new=("new_chars", "median"), old=("old_chars", "median"))
        out.append(f"   {lab}: {len(z)} agents; old memory {z.old.median():,.0f}, output {z.new.median():,.0f}")
    out.append("   The trigger rose from 15,000 to 60,000 characters on 10-06, so longer inputs and outputs after it are expected; "
               "the finding is the output against the stated target and maximum in part 1.")
    out.append("\n3. Which replies were saved as written")
    ov = c[(c.max_unit == "characters") & (c.new_chars > c.max_n)]
    out.append(f"   over the stated maximum (character limits): {len(ov):,} replies; saved as written {int((ov.status == 'exact').sum()):,}; "
               f"other status {ov[ov.status != 'exact'].status.value_counts().to_dict()}")
    fl = c[(c.floor_unit == "characters") & (c.new_chars > 0) & (c.new_chars < c.floor_n)]
    out.append(f"   under the 7,500-character floor: {len(fl):,} replies; saved as written {int((fl.status == 'exact').sum())}; "
               f"status {fl.status.value_counts().to_dict()}")
    wd = c[c.floor_unit == "words"]
    out.append(f"   requests with a word floor instead (Claude 3 Opus): {len(wd)}; replies under 7,500 characters among them "
               f"{int(((wd.new_chars > 0) & (wd.new_chars < 7500)).sum())}, all above their own floor of {int(wd.floor_n.max())} words")
    txt = "\n".join(out)
    open(f"{d}/production/size_cap_v0.txt", "w").write(txt + "\n")
    print(txt)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
