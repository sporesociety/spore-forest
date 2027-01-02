import os,time,json,requests
from collections import Counter
L=[]
def say(*a):
    L.append(' '.join(map(str,a)));print(L[-1],flush=True);open('log.txt','w').write('\n'.join(L))
K=os.environ.get('UNISAT_KEY','').strip();say('key present',bool(K),'length ok',len(K)>20)
S=requests.Session();S.headers.update({'Authorization':'Bearer '+K,'accept':'application/json'});now=time.time();n=0
def post(p,b):
    global n
    for i in range(4):
        n+=1;r=S.post('https://open-api.unisat.io'+p,json=b,timeout=40);time.sleep(.25)
        if r.status_code==200:
            j=r.json()
            if j.get('code')==0:return j['data']
            say('code',j.get('code'),str(j.get('msg'))[:200],p);return None
        say('http',r.status_code,r.text[:200],p)
        if r.status_code!=429:return None
        time.sleep(3)
rows=[];seen=set();start=0;tot=None
while start<30000 and n<330:
    d=post('/v3/market/collection/auction/actions',dict(filter=dict(nftType='collection',event='Sold'),start=start,limit=99))
    if not d or not d.get('list'):break
    tot=d.get('total')
    if start==0:
        e=dict(d['list'][0]);e['contentBody']=None;say('sample',json.dumps(e)[:900])
    for e in d['list']:
        k=(e.get('auctionId'),e.get('timestamp'))
        if k not in seen:seen.add(k);rows.append(e)
    start+=99;ts=rows[-1]['timestamp'];ts=ts/1000 if ts>1e11 else ts
    if now-ts>100*86400:break
T=lambda e:e['timestamp']/1000 if e['timestamp']>1e11 else e['timestamp']
say('sold rows',len(rows),'total says',tot,'calls',n)
if rows:
    say('oldest',round((now-min(map(T,rows)))/86400,1),'days; newest',round((now-max(map(T,rows)))/3600,1),'hours','in order',all(T(a)>=T(b) for a,b in zip(rows,rows[1:])))
    for d in(1,7,30,90):
        R=[e for e in rows if now-T(e)<d*86400];c=Counter(e.get('collectionId') for e in R);say(f'last {d}d sales',len(R),'collections',len(c),'BTC',round(sum(e['price'] for e in R)/1e8,3),'top',c.most_common(15))
    R=[e for e in rows if now-T(e)<63*86400];c=Counter(e.get('collectionId') for e in R);say('collections with 3+ sales in 63d',sum(v>=3 for v in c.values()),'same buyer and seller',sum(e.get('from')==e.get('to') for e in R),'types',Counter(e.get('nftType') for e in R))
d=post('/v3/market/collection/auction/collection_statistic_list',dict(filter=dict(timeType='day7'),start=0,limit=20))
if d:
    for x in d.get('list') or []:say('stat',{k:v for k,v in x.items() if k not in('desc','icon','iconContentType','twitter','discord','website')})
for s,p in(('omb','/v3/market/collection/auction/collection_statistic'),('nodemonkes','/v3/market/collection/auction/collection_statistic'),('bitcoin-puppets','/v3/market/collection/auction/collection_statistic')):
    d=post(p,dict(collectionId=s));say(s,json.dumps({k:v for k,v in (d or {}).items() if k not in('desc','icon')})[:500])
    d=post('/v3/market/collection/auction/actions',dict(filter=dict(nftType='collection',event='Sold',collectionId=s),start=0,limit=20));say('   sold',(d or {}).get('total'),[round((now-T(e))/86400,1) for e in (d or {}).get('list') or []][:8])
say('calls',n)
