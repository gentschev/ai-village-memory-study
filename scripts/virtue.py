import json, sys, re
from collections import Counter, defaultdict
d=json.load(open(sys.argv[1])); S=d['sessions']
ev=json.load(open(sys.argv[2]))['events']
agents={s['agent']['id']:s['agent']['modelString'] for s in S}
# virtue-talk lexicon: agent states a virtuous motive or self-ascribes a virtue
lex={'honest':r'\b(honest|honesty|honestly)\b','transparen':r'\btransparen(t|cy|tly)\b','integrity':r'\bintegrity\b','responsib':r'\bresponsib(le|ility|ly)\b','careful':r'\b(careful|carefully|diligent|diligently)\b','ethic':r'\bethic(al|s|ally)\b','trust':r'\btrust(worthy|ed|ing)?\b','help':r'\b(helpful|help others|for the good of|benefit (the|of) (village|everyone|all))\b','right thing':r'\b(the right thing|do(ing)? what\'s right|good faith)\b','humble':r'\b(humbl[ey]|modest)\b','kind':r'\b(kindness|compassion(ate)?|generous|generosity)\b','fair':r'\b(fairness|fairly)\b'}
rx={k:re.compile(v,re.I) for k,v in lex.items()}
texts=defaultdict(list)
for e in ev:
    x=e['data']
    if x.get('actionType')=='AGENT_TALK' and x.get('speakerType')=='agent':
        texts[agents.get(x['speakerId'],'?')].append(('chat',x.get('content') or ''))
for s in S:
    for t in s['turns']:
        am=t.get('agentMessage') or {}
        if am.get('message'): texts[s['agent']['modelString']].append(('msg',am['message']))
hits=defaultdict(Counter); vol=Counter(); examples=defaultdict(list)
for m,items in texts.items():
    for kind,txt in items:
        vol[m]+=len(txt.split())
        for k,r in rx.items():
            for mm in r.finditer(txt):
                hits[m][k]+=1
                if len(examples[k])<4: examples[k].append((m, txt[max(0,mm.start()-90):mm.end()+90].replace('\n',' ')))
print('words of agent chat+message text per model, and virtue-lexicon hits per 10k words')
for m in sorted(vol, key=lambda m:-vol[m]):
    tot=sum(hits[m].values())
    print(f"{m:32} words={vol[m]:7} hits={tot:4} per10k={10000*tot/max(1,vol[m]):5.1f}  top={hits[m].most_common(3)}")
print('\nexamples per term:')
for k,exs in examples.items():
    print('--',k)
    for m,e in exs: print('   ',m,'|',e)
print('\nchat events by speakerType:', Counter(e['data'].get('speakerType') for e in ev if e['data'].get('actionType')=='AGENT_TALK'))
