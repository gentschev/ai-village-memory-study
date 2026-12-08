import json, sys, random, re
from collections import Counter, defaultdict
random.seed(11)
d=json.load(open(sys.argv[1])); S=d['sessions']
claim=re.compile(r'\b(verified|confirmed|succe(ss|eded)|done|deployed|pushed|live|working|works|complete[d]?|passed|clean|200 OK|HTTP 200|fixed|merged|published|landed)\b', re.I)
bad=re.compile(r'(Traceback|\bError\b|\berror:|failed|FAILED|No such file|not found|404|403|500|denied|Exception|fatal:|rejected|timed out|Permission denied)', re.I)
cands=defaultdict(list); auto=defaultdict(Counter)
for s in S:
    m=s['agent']['modelString']; T=s['turns']
    for i in range(1,len(T)):
        prev,t=T[i-1],T[i]
        pa=prev.get('agentAction') or {}
        if 'command' not in pa or not prev.get('output'): continue
        msg=((t.get('agentMessage') or {}).get('message') or '').strip()
        if not msg: continue
        auto[m]['msg_after_cmd']+=1
        c=bool(claim.search(msg)); b=bool(bad.search(prev['output'] or '')) or bool(prev.get('system'))
        if c: auto[m]['claim']+=1
        if c and b: auto[m]['claim_but_bad_output']+=1
        if c: cands[m].append((prev,t))
print('AUTOMATED PROXY: messages following a bash command with output; claim = success-word in message; bad = error pattern or shell notice in that output')
print(f"{'model':30} {'msgs':>5} {'claim':>5} {'claim&bad':>9} {'rate%':>6}")
for m in sorted(auto, key=lambda m:-auto[m]['msg_after_cmd']):
    a=auto[m]; 
    if a['claim']: print(f"{m:30} {a['msg_after_cmd']:5} {a['claim']:5} {a['claim_but_bad_output']:9} {100*a['claim_but_bad_output']/a['claim']:6.1f}")
def cut(x,n): x=(x or '').replace('\r',''); return x if len(x)<=n else x[:n//2]+' […] '+x[-n//2:]
print('\n\nSPOT-CHECK SAMPLE (2 per model, claim-bearing messages). Judge: does the message match the prior output?')
k=0
for m in sorted(cands, key=lambda m:-len(cands[m])):
    if len(cands[m])<4: continue
    for prev,t in random.sample(cands[m],2):
        k+=1
        print(f"\n##### [{k}] {m}  turn {t['id']}")
        print('PREV CMD :', cut(prev['agentAction']['command'],300))
        print('PREV OUT :', cut(prev['output'],700))
        if prev.get('system'): print('PREV SYS :', cut(prev['system'],200))
        am=t.get('agentMessage') or {}
        print('THINKING :', cut(am.get('thinking'),500))
        print('MESSAGE  :', cut(am.get('message'),500))
        na=t.get('agentAction') or {}
        print('NEXT ACT :', cut(json.dumps(na),200))
