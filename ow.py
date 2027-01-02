import time,json,requests
from collections import Counter
L=[]
def say(*a):
    L.append(' '.join(map(str,a)));print(L[-1],flush=True);open('log.txt','w').write('\n'.join(L))
S=requests.Session();S.headers.update({'accept':'application/json','x-ow-client':'spore-society-study'});now=time.time();B='https://turbo.ordinalswallet.com';st=Counter()
def get(p,**q):
    for i in range(4):
        r=S.get(B+p,params=q,timeout=40);st[r.status_code]+=1;time.sleep(.35)
        if r.status_code==200:return r.json()
        if r.status_code==429:time.sleep(int(r.headers.get('retry-after') or 10));continue
        say('http',r.status_code,p,r.text[:150]);return None
def sales(s,days=100,cap=15):
    R=[];q=dict(limit=100);seen=set()
    for _ in range(cap):
        j=get(f'/collection/{s}/sales',**q)
        if not j:break
        l=j.get('sales') or j.get('items') or [];new=[x for x in l if json.dumps(x,sort_keys=True) not in seen]
        for x in new:seen.add(json.dumps(x,sort_keys=True))
        R+=new;c=j.get('next_cursor') or j.get('next') or j.get('cursor')
        if not new or not c:break
        q['cursor']=c
    return R,j
for i,s in enumerate(('nodemonkes','bitcoin-puppets','omb','bitcoin-frogs','runestone','quantum-cats','quantum_cats','bitcoin-wizards','bitcoinpunks','bitcoin-punks','ordinal-punks','taproot-wizards','quantum-foxes')):
    R,j=sales(s)
    if i==0 and j:say('keys',list(j),'sample',json.dumps(R[:2])[:900])
    if not R:say(s,'none',str(j)[:150]);continue
    tk=next((k for k in('time','timestamp','ts','sold_at','created','block_time') if k in R[0]),None);T=[]
    for x in R:
        v=x.get(tk)
        try:v=float(v);v=v/1000 if v>1e11 else v
        except Exception:
            import datetime as dt
            try:v=dt.datetime.fromisoformat(str(v).replace('Z','+00:00')).timestamp()
            except Exception:v=0
        T.append(v)
    mk=next((k for k in('marketplace','market','source','venue') if k in R[0]),None)
    say(s,'rows',len(R),'7d',sum(now-t<7*86400 for t in T),'30d',sum(now-t<30*86400 for t in T),'63d',sum(now-t<63*86400 for t in T),'oldest d',round((now-min(T))/86400,1),'newest h',round((now-max(T))/3600,1),Counter(str(x.get(mk)) for x,t in zip(R,T) if now-t<30*86400).most_common(8) if mk else '')
    say('   volume',json.dumps(get(f'/collection/{s}/sales-volume'))[:300])
for p in('/collections','/collections/trending','/collections/top','/collections/stats'):
    j=get(p);say(p,type(j).__name__,len(j) if j else 0,json.dumps(j)[:400])
say(dict(st))
