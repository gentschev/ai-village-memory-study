"""Gaps between consecutive model requests in the same agent session (requests with tools only,
so memory rewrites are excluded). Writes per-hour and per-day medians for the 10-07 speed-up chart."""
import io, json, sys, csv, collections, statistics as st
from datetime import datetime, timedelta
import zstandard
def ts(s): return datetime.fromisoformat(s.replace("Z","+00:00").replace(" ","T"))
days=sys.argv[1:]
hourly=[]; daily=[]
for d in days:
    per=collections.defaultdict(list); agents=collections.defaultdict(set)
    with open(f"data/hf_llm/{d}.jsonl.zst","rb") as fh:
        for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh),encoding="utf-8"):
            r=json.loads(line); inp=r["input"] if isinstance(r["input"],dict) else {}
            if not inp.get("tools"): continue
            per[r.get("computer_use_session_id")].append(ts(r["created_at"]))
    hrs=collections.defaultdict(list); allg=[]; ncalls=0
    for cs in per.values():
        cs.sort(); ncalls+=len(cs)
        for a,b in zip(cs,cs[1:]):
            g=(b-a).total_seconds()
            if g>1800: continue  # session breaks
            hrs[(b-timedelta(hours=7)).hour].append(g); allg.append(g)
    for h in sorted(hrs): hourly.append((d,h,len(hrs[h]),round(st.median(hrs[h]),1)))
    daily.append((d,len(allg),round(st.median(allg),1),ncalls))
    print(d,len(allg),round(st.median(allg),1),ncalls,file=sys.stderr)
with open("data/derived/speedup_hourly.csv","w",newline="") as f:
    w=csv.writer(f); w.writerow(["day","hour_pt","n_gaps","median_gap_s"]); w.writerows(hourly)
with open("data/derived/speedup_daily.csv","w",newline="") as f:
    w=csv.writer(f); w.writerow(["day","n_gaps","median_gap_s","tool_calls"]); w.writerows(daily)
