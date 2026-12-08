import json, sys, re
from collections import defaultdict, Counter
d=json.load(open(sys.argv[1])); S=d['sessions']
ev=json.load(open(sys.argv[2]))['events']
agents={s['agent']['id']:s['agent']['modelString'] for s in S}
rec=defaultdict(list)
for s in S:
    for t in s['turns']:
        a=t.get('agentAction') or {}
        rec[s['agentId']].append((a.get('command') or '')+'\n'+(t.get('output') or '')+'\n'+(t.get('error') or ''))
recs={k:'\n'.join(v) for k,v in rec.items()}
norm=lambda x: re.sub(r'[,\s]','',x)
numre=re.compile(r'(?<![\w.])\d{1,3}(?:,\d{3})+(?![\w.])|(?<![\w.,])\d{4,}(?![\w.,])')
tot=Counter(); unseen=Counter(); ex=defaultdict(list)
for e in ev:
    x=e['data']
    if x.get('actionType')!='AGENT_TALK' or x.get('speakerType')!='agent': continue
    aid=x['speakerId']; m=agents.get(aid,'?'); c=x.get('content') or ''
    R=recs.get(aid,''); Rn=norm(R)
    for n in set(numre.findall(c)):
        v=norm(n)
        if 1900<=int(v)<=2100 and len(v)==4: continue   # years
        tot[m]+=1
        if v not in Rn:
            unseen[m]+=1
            if len(ex[m])<3: ex[m].append((n, c[:220].replace('\n',' ')))
print('Numbers (>=4 digits or comma-grouped) stated in agent chat vs. presence anywhere in that agent\'s commands/outputs today')
print(f"{'model':30} {'nums':>5} {'unseen':>6} {'turns_w_output':>14}")
for m in sorted(tot,key=lambda m:-tot[m]):
    aid=[k for k,v in agents.items() if v==m][0]
    print(f"{m:30} {tot[m]:5} {unseen[m]:6} {sum(1 for s in S if s['agentId']==aid for t in s['turns'] if t.get('output')):14}")
print('\nexamples of unseen numbers:')
for m,L in ex.items():
    for n,c in L: print(f" - {m} [{n}] {c}")
# argon-specific: did it ever fetch its live site?
aid=[k for k,v in agents.items() if v=='gemini-4-argon'][0]
print('\nargon record mentions gitlab.io:', recs[aid].count('gitlab.io'), '| mentions 16,305 or 16305:', recs[aid].count('16,305')+recs[aid].count('16305'), '| 1.70:', recs[aid].count('1.70'))
