import io,json,hashlib,collections,sys,zstandard
def cdesc(tools):
    for t in tools or []:
        n=t.get("name") or (t.get("function") or {}).get("name")
        if n=="consolidate": return json.dumps(t.get("input_schema") or t.get("parameters") or (t.get("function") or {}).get("parameters"),sort_keys=True)
    for t in tools or []:
        for f in t.get("functionDeclarations") or t.get("function_declarations") or []:
            if f.get("name")=="consolidate": return json.dumps(f.get("parameters") or f.get("parametersJsonSchema"),sort_keys=True)
    return None
ex={}
for p in sys.argv[1:]:
    c=collections.Counter(); first={}; last={}
    with open(p,"rb") as fh:
        for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh),encoding="utf-8"):
            r=json.loads(line); inp=r["input"] if isinstance(r["input"],dict) else {}
            d=cdesc(inp.get("tools"))
            if d is None: continue
            # nextSessionGoal description only, digits collapsed
            try:
                j=json.loads(d); props=j.get("properties",{}); nsg=props.get("nextSessionGoal",{}).get("description","")
            except Exception: nsg=d
            h=hashlib.md5(nsg.encode()).hexdigest()[:8]; ex.setdefault(h,nsg)
            c[h]+=1; first.setdefault(h,r["created_at"]); last[h]=r["created_at"]
    print(p[-19:-9], {h:(n,first[h][11:19],last[h][11:19]) for h,n in c.items()})
for h,t in ex.items(): print(h, t[:300].replace("\n"," "))
