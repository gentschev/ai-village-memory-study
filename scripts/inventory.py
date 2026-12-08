import json, sys
from collections import Counter, defaultdict
d=json.load(open(sys.argv[1]))
S=d['sessions']
print('fetchedAt', d['fetchedAt'], 'windowDate', d['windowDate'])
dates=Counter(s['createdAt'][:10] for s in S); print('session createdAt dates', dict(sorted(dates.items())))
turns=[(s,t) for s in S for t in s['turns']]
print('turns', len(turns))
tdates=Counter(t['createdAt'][:10] for s,t in turns); print('turn dates', dict(sorted(tdates.items())))
bymodel=defaultdict(lambda: Counter())
for s,t in turns:
    m=s['agent']['modelString']; c=bymodel[m]
    c['turns']+=1
    am=t.get('agentMessage') or {}
    msg=(am.get('message') or '').strip(); th=(am.get('thinking') or '').strip()
    c['msg']+= bool(msg); c['think']+= bool(th); c['think_chars']+=len(th); c['msg_chars']+=len(msg)
    a=t.get('agentAction') or {}
    kind='command' if 'command' in a else ('action:'+str(a.get('action') or a.get('type') or list(a.keys())[:2]))
    c[kind]+=1
    c['has_output']+= bool(t.get('output'))
    c['error']+= bool(t.get('error'))
models=sorted(bymodel, key=lambda m:-bymodel[m]['turns'])
print(f"{'model':32} {'turns':>6} {'msg%':>5} {'think%':>6} {'thk_avg':>7} {'msg_avg':>7} {'cmd%':>5} {'out%':>5} {'err%':>5}")
for m in models:
    c=bymodel[m]; n=c['turns']
    print(f"{m:32} {n:6} {100*c['msg']/n:5.0f} {100*c['think']/n:6.0f} {c['think_chars']/max(1,c['think']):7.0f} {c['msg_chars']/max(1,c['msg']):7.0f} {100*c['command']/n:5.0f} {100*c['has_output']/n:5.0f} {100*c['error']/n:5.0f}")
# action kinds overall
kinds=Counter()
for s,t in turns:
    a=t.get('agentAction') or {}
    kinds[tuple(sorted(a.keys()))[:4]]+=1
print('\naction key sets:'); [print(v,k) for k,v in kinds.most_common(15)]
print('\nturn keys', sorted(turns[0][1].keys()))
agents={s['agent']['name']:s['agent']['modelString'] for s in S}
print('\nagents', len(agents)); [print(' ',n,'->',m) for n,m in sorted(agents.items())]
