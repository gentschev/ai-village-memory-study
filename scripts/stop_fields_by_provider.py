import io, json, sys, collections
import zstandard
tally=collections.Counter(); models=collections.defaultdict(set)
def walk(o,model):
    items=o if isinstance(o,list) else [o]
    for it in items:
        if not isinstance(it,dict): continue
        for k in ("stop_reason","finish_reason","finishReason","status","native_finish_reason"):
            if k in it and it[k] is not None: tally[(model,k,str(it[k]))]+=1
        if isinstance(it.get("incomplete_details"),dict): tally[(model,"incomplete",str(it["incomplete_details"].get("reason")))]+=1
        if it.get("refusal"): tally[(model,"refusal_field","nonempty")]+=1
        c=it.get("content")
        if isinstance(c,list):
            for b in c:
                if isinstance(b,dict) and b.get("type")=="refusal": tally[(model,"content_type","refusal")]+=1
        for ch in it.get("choices") or []:
            if isinstance(ch,dict):
                walk(ch,model)
                if isinstance(ch.get("message"),dict) and ch["message"].get("refusal"): tally[(model,"msg_refusal","nonempty")]+=1
        for cand in it.get("candidates") or []: walk(cand,model)
        if isinstance(it.get("promptFeedback"),dict): tally[(model,"promptFeedback",str(it["promptFeedback"].get("blockReason")))]+=1
        for x in it.get("output") or [] if isinstance(it.get("output"),list) else []:
            walk(x,model)
for p in sys.argv[1:]:
    with open(p,"rb") as fh:
        for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh),encoding="utf-8"):
            r=json.loads(line); inp=r["input"] if isinstance(r["input"],dict) else {}
            m=str(inp.get("model"))
            fam=("claude" if "claude" in m else "gpt/o" if ("gpt" in m or m.startswith("o")) else "gemini" if "gemini" in m else m.split("/")[0])
            walk(r.get("output"),fam)
for k,v in sorted(tally.items()): print(k,v)
