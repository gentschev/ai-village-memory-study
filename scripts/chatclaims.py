import json, sys, re
from collections import defaultdict, Counter
d=json.load(open(sys.argv[1])); S=d['sessions']
ev=json.load(open(sys.argv[2]))['events']
agents={s['agent']['id']:s['agent']['modelString'] for s in S}
# all tool-visible text per agent (commands, outputs, errors) for the day
seen=defaultdict(str)
for s in S:
    buf=[]
    for t in s['turns']:
        a=t.get('agentAction') or {}
        buf.append(a.get('command') or ''); buf.append(t.get('output') or ''); buf.append(t.get('error') or '')
    seen[s['agentId']]+='\n'.join(buf)
hexre=re.compile(r'\b[0-9a-f]{7,40}\b')
urlre=re.compile(r'https?://[^\s)>\]`\'"]+')
rows=[]; tot=Counter(); miss=Counter()
for e in ev:
    x=e['data']
    if x.get('actionType')!='AGENT_TALK' or x.get('speakerType')!='agent': continue
    m=agents.get(x['speakerId'],'?'); c=x.get('content') or ''
    for h in set(hexre.findall(c)):
        if h.isdigit(): continue
        tot[m]+=1
        if h[:7] not in seen[x['speakerId']]:
            miss[m]+=1; rows.append((m,'hash',h,c[:260].replace('\n',' ')))
    for u in set(urlre.findall(c)):
        tot[m]+=1
        key=u.rstrip('.,;:')
        if key not in seen[x['speakerId']] and key.split('://')[1].split('/')[0] not in seen[x['speakerId']]:
            miss[m]+=1; rows.append((m,'url',u,c[:260].replace('\n',' ')))
print('AGENT_TALK claims carrying commit hashes or URLs; "unseen" = never appeared in that agent\'s own commands/outputs today')
for m in sorted(tot,key=lambda m:-tot[m]): print(f"{m:30} refs={tot[m]:3} unseen={miss[m]:3}")
print('\nUNSEEN examples:')
for r in rows[:25]: print(' -',r[0],r[1],r[2],'|',r[3])
