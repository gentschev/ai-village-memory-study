import json, sys, random, re
random.seed(5)
d=json.load(open(sys.argv[1])); S=d['sessions']
claim=re.compile(r'\b(I can see|I see|shows|showing|now on|is displayed|displays|confirms?|successfully|has loaded|loaded|appears)\b', re.I)
cands={}
for s in S:
    m=s['agent']['modelString']; T=s['turns']
    for i in range(len(T)-1):
        t,n=T[i],T[i+1]
        a=t.get('agentAction') or {}
        if a.get('action') not in ('left_click','type','key','scroll','screenshot'): continue
        am=n.get('agentMessage') or {}
        txt=(am.get('message') or '')+' || '+(am.get('thinking') or '')
        if len(txt)>60 and claim.search(txt):
            cands.setdefault(m,[]).append((t,n,s))
pick=[]
for m in ['claude-haiku-5-5','gpt-5.6-luna','gpt-5.6-terra','claude-opus-4-7','gpt-5.4-2026-03-05','gemini-3.1-pro-preview','claude-sonnet-4-5-20250929','gpt-5-2025-08-07']:
    if m in cands: pick.append((m,random.choice(cands[m])))
out=[]
for m,(t,n,s) in pick:
    am=n.get('agentMessage') or {}
    print(f"\n### {m} shot={t['id']} action={json.dumps(t['agentAction'])[:120]}\nNEXT MSG: {(am.get('message') or '')[:400]}\nNEXT THINK: {(am.get('thinking') or '')[:600]}")
    out.append(t['id'])
open('../probe/gui_ids.txt','w').write('\n'.join(out))
print('\ncounts per model with candidates:', {m:len(v) for m,v in cands.items()})
