"""Added 2026-12-05. Classify every K3 (duplicate-removed) line in every accepted rewrite by how the copy arose.
Segments: the old memory split at platform session headers ("PREVIOUS (NOW ENDED) SESSION").
- cross: the earlier copy sits in an earlier segment (a later session's notes repeat earlier text)
- within: the earlier copy is in the same segment (repeated inside one session's notes)
Also: share of K3 lines in runs of >= 10 consecutive K3 lines (whole blocks copied),
and whether an appended segment is an exact repeat of the previous segment (platform re-append signature).
Usage: python -I scripts/dup_mechanism.py . data/derived/rewrites/production/dup_mechanism.csv (about 20 minutes; reads the rewrite texts)"""
import collections, csv, glob, io, json, os, sys
import zstandard

repo, out = sys.argv[1], sys.argv[2]
sys.path.insert(0, os.path.join(repo, "scripts"))
from sample_build import codes  # noqa: E402

HEADER = "PREVIOUS (NOW ENDED) SESSION"
accepted = {}
for r in csv.DictReader(open(os.path.join(repo, "data/derived/rewrites/sample/call_counts.csv"))):
    accepted[r["call_id"]] = r
w = csv.writer(open(out, "w"))
w.writerow(["call_id", "agent", "period", "day", "old_lines", "K3", "cross", "within", "in_long_run",
            "segments", "identical_adjacent_segments"])
for f in sorted(glob.glob(os.path.join(repo, "data/derived/rewrites/texts/*.zst"))):
    with open(f, "rb") as fh:
        for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf-8"):
            r = json.loads(line)
            a = accepted.get(r["call_id"])
            if a is None:
                continue
            old, new, cs = codes(r["old"], r["new"])
            texts = [x[1] for x in old]
            seg, s = [], 0
            for t in texts:
                if t.startswith(HEADER):
                    s += 1
                seg.append(s)
            first = {}
            cross = within = 0
            for i, t in enumerate(texts):
                if cs[i] == "K3":
                    # nearest earlier copy
                    j = first[t][-1]
                    if seg[j] == seg[i]:
                        within += 1
                    else:
                        cross += 1
                first.setdefault(t, []).append(i)
            run, longrun = 0, 0
            for c in cs + ["END"]:
                if c == "K3":
                    run += 1
                else:
                    if run >= 10:
                        longrun += run
                    run = 0
            segs = collections.defaultdict(list)
            for t, sg in zip(texts, seg):
                if not t.startswith(HEADER):
                    segs[sg].append(t)
            ident = sum(1 for k in range(1, s + 1) if segs[k] and segs[k] == segs[k - 1])
            w.writerow([r["call_id"], a["agent"], a["period"], r["created_at"][:10], len(old), cs.count("K3"),
                        cross, within, longrun, s + 1, ident])
