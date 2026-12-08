import json, sys, random
from collections import Counter
random.seed(1)
d=json.load(open(sys.argv[1])); S=d['sessions']
turns=[(s,t) for s in S for t in s['turns']]
def model(s): return s['agent']['modelString']
# empty-action turns: what else do they carry?
empty=[(s,t) for s,t in turns if not t.get('agentAction')]
c=Counter()
for s,t in empty:
    am=t.get('agentMessage') or {}
    c[( 'msg' if (am.get('message') or '').strip() else '-', 'think' if (am.get('thinking') or '').strip() else '-', 'out' if t.get('output') else '-', 'err' if t.get('error') else '-', 'sys' if t.get('system') else '-')]+=1
print('empty-action turn field combos:'); [print(' ',v,k) for k,v in c.most_common()]
print('\nsystem field samples:'); 
sysvals=Counter((t.get('system') or '')[:80] for s,t in turns if t.get('system'))
[print(' ',v,repr(k)) for k,v in sysvals.most_common(8)]
print('\nerror samples:'); errs=Counter((t.get('error') or '')[:100] for s,t in turns if t.get('error')); [print(' ',v,repr(k)) for k,v in errs.most_common(6)]
# GUI action kinds
ga=Counter((t['agentAction'].get('action')) for s,t in turns if t.get('agentAction') and 'action' in t['agentAction'])
print('\nGUI action kinds:', ga.most_common(20))
# show 3 examples of empty-action turns from claude-haiku-5-5 and gpt-5.5 with context
for m in ['claude-haiku-5-5','gpt-5.5']:
    ex=[(s,t) for s,t in empty if model(s)==m]
    print(f'\n==== {m}: {len(ex)} empty-action turns')
    for s,t in random.sample(ex, 3):
        print(json.dumps({k:(v if k!='agentMessage' else {kk:(vv[:300] if isinstance(vv,str) else vv) for kk,vv in (v or {}).items()}) for k,v in t.items() if k not in ('sessionId',)}, indent=1)[:900])
