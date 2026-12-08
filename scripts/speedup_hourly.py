import io, json, sys, collections, statistics as st
from datetime import datetime, timedelta
import zstandard
def ts(s): return datetime.fromisoformat(s.replace("Z","+00:00").replace(" ","T"))
for p in sys.argv[1:]:
    per=collections.defaultdict(list)
    with open(p,"rb") as fh:
        for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh),encoding="utf-8"):
            r=json.loads(line); inp=r["input"] if isinstance(r["input"],dict) else {}
            if not inp.get("tools"): continue
            per[r.get("computer_use_session_id")].append(ts(r["created_at"]))
    hrs=collections.defaultdict(list)
    for cs in per.values():
        cs.sort()
        for a,b in zip(cs,cs[1:]):
            h=(b-timedelta(hours=7)).strftime("%m-%d %H")  # PDT
            hrs[h].append((b-a).total_seconds())
    for h in sorted(hrs): print(h, len(hrs[h]), round(st.median(hrs[h]),1))
