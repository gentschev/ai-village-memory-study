import io, json, sys, collections, statistics as st
from datetime import datetime
import zstandard
def ts(s): return datetime.fromisoformat(s.replace("Z","+00:00").replace(" ","T"))
def usage(o):
    items = o if isinstance(o,list) else [o]
    for it in items:
        if not isinstance(it,dict): continue
        u = it.get("usage") or it.get("usageMetadata")
        if isinstance(u,dict):
            out = u.get("output_tokens") or u.get("completion_tokens") or u.get("candidatesTokenCount")
            inp = u.get("input_tokens") or u.get("prompt_tokens") or u.get("promptTokenCount")
            cr = (u.get("cache_read_input_tokens") or 0)
            return out, (inp or 0)+cr
    return None, None
for p in sys.argv[1:]:
    per = collections.defaultdict(list)
    n=0
    with open(p,"rb") as fh:
        for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh),encoding="utf-8"):
            r=json.loads(line); n+=1
            inp=r["input"] if isinstance(r["input"],dict) else {}
            if not inp.get("tools"): continue  # skip rewrite calls
            o,i=usage(r.get("output"))
            per[r.get("computer_use_session_id")].append((ts(r["created_at"]),r["agent_id"],len(line),o,i))
    gaps=[];sizes=[];outs=[];ins=[];agents=collections.Counter()
    for sid,cs in per.items():
        cs.sort()
        for a,b in zip(cs,cs[1:]):
            gaps.append((b[0]-a[0]).total_seconds())
        for c in cs:
            agents[c[1]]+=1; sizes.append(c[2])
            if c[3]: outs.append(c[3])
            if c[4]: ins.append(c[4])
    q=lambda xs,k: round(st.quantiles(xs,n=10)[k-1]) if len(xs)>10 else None
    print(p[-19:-10], "calls",sum(agents.values()),"agents",len(agents),"sessions",len(per),
          "gap_med",round(st.median(gaps),1),"gap_p90",q(gaps,9),
          "reqbytes_med",round(st.median(sizes)),"in_tok_med",st.median(ins) if ins else None,
          "out_tok_med",st.median(outs) if outs else None, flush=True)
