import io, json, sys, collections, bisect, statistics as st
from datetime import datetime
import zstandard
def ts(s): return datetime.fromisoformat(s.replace("Z","+00:00").replace(" ","T")).replace(tzinfo=None)
days=sys.argv[1:]
turns=collections.defaultdict(list); acts=collections.Counter()
with open("data/hf/main-village/computer_use_turns.jsonl") as f:
    for line in f:
        if not any(d in line[:2000] or True for d in days): pass
        r=json.loads(line); c=r["created_at"]
        if c[:10] not in ("2026-10-06","2026-10-07","2026-10-08"): continue
        turns[r["session_id"]].append((ts(c),(r.get("agent_action") or {}).get("action") if isinstance(r.get("agent_action"),dict) else None))
for v in turns.values(): v.sort()
for d in days:
    calls=collections.defaultdict(list)
    with open(f"data/hf_llm/{d}.jsonl.zst","rb") as fh:
        for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh),encoding="utf-8"):
            r=json.loads(line); inp=r["input"] if isinstance(r["input"],dict) else {}
            if not inp.get("tools"): continue
            s=r.get("computer_use_session_id")
            if s in turns: calls[s].append(ts(r["created_at"]))
    lat=[];post=[];byact=collections.defaultdict(list)
    for s,cs in calls.items():
        cs.sort(); tt=turns[s]; times=[t for t,_ in tt]
        for i,c in enumerate(cs):
            j=bisect.bisect_left(times,c)
            if j>=len(times): continue
            t,a=tt[j]
            nxt=cs[i+1] if i+1<len(cs) else None
            if nxt and t<=nxt:
                lat.append((t-c).total_seconds()); post.append((nxt-t).total_seconds()); byact[a].append((nxt-t).total_seconds())
    print(d,"n",len(lat),"call->turn med",round(st.median(lat),1),"turn->nextcall med",round(st.median(post),1))
    for a,xs in sorted(byact.items(),key=lambda x:-len(x[1]))[:7]: print("   ",a,len(xs),round(st.median(xs),1))
