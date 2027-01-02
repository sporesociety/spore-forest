import os,time,json,requests
from collections import Counter,defaultdict
S=requests.Session();S.headers.update({'accept':'application/json','x-api-key':os.environ['OPENSEA_API_KEY'].strip()});API='https://api.opensea.io/api/v2';L=[]
def say(*a):
    s=' '.join(map(str,a));print(s,flush=True);L.append(s);open('log.txt','w').write('\n'.join(L))
n=0;bad=Counter()
def get(p,**q):
    global n
    for i in range(6):
        n+=1
        try:r=S.get(API+p,params={k:v for k,v in q.items() if v is not None},timeout=40)
        except Exception as e:bad['net']+=1;time.sleep(3);continue
        if r.status_code==200:return r.json()
        bad[r.status_code]+=1
        if r.status_code in(429,500,502,503,504):time.sleep(4*(i+1));continue
        say('http',r.status_code,p,r.text[:200]);return None
now=int(time.time());t0=time.time()
def span(name,a,b,maxp):
    nx=None;ch=Counter();vol=defaultdict(Counter);col=defaultdict(Counter);pg=0;seen=set();last=None;m=n;t=time.time();first=None;keys=None;nc=Counter()
    while pg<maxp:
        j=get('/events',event_type='sale',after=a,before=b,limit=200,next=nx)
        if not j:break
        ev=j.get('asset_events') or [];pg+=1
        for e in ev:
            if keys is None:keys=json.dumps(e)[:1500]
            c=e.get('chain');s=(e.get('nft') or {}).get('collection');ts=int(e['event_timestamp']);first=first or ts;last=ts
            k=(e.get('transaction'),(e.get('nft') or {}).get('identifier'),s,ts)
            if k in seen:nc['dup']+=1
            seen.add(k);ch[c]+=1;col[c][s]+=1;y=e.get('payment') or {}
            try:vol[c][y['symbol']]+=int(y['quantity'])/10**int(y['decimals'])
            except Exception:nc['nopay']+=1
        nx=j.get('next')
        if not nx:break
    say('##',name,'pages',pg,'events',sum(ch.values()),'span_h',round((first-last)/3600,2) if last else None,'done' if not nx else 'MORE',round(time.time()-t),'s',dict(nc))
    for c,k in ch.most_common():say('  ',c,k,'collections',len(col[c]),{a:round(b,2) for a,b in vol[c].most_common(4)},col[c].most_common(6))
    return keys
k=span('last 6h',now-6*3600,now,400);say(k)
for d in(7,35,63,90):span(f'1h {d} days ago',now-d*86400,now-d*86400+3600,60)
for ch in('ethereum','solana','bitcoin','base','polygon','abstract','ape_chain','ronin'):
    j=get('/collections',chain=ch,order_by='seven_day_volume',limit=12)
    say('TOP',ch,[c.get('collection') for c in (j or {}).get('collections') or []])
    j=get('/events',event_type='sale',chain=ch,limit=5,after=now-3600);say('   chain filter?',Counter(e.get('chain') for e in (j or {}).get('asset_events') or []))
for s in('mad-lads','madlads','claynosaurz','degods','degods-eth','mfers','autoglyphs','nodemonkes','bitcoin-puppets','runestone'):
    j=get('/collections/'+s);say(s,(j or {}).get('name'),[c.get('chain') for c in (j or {}).get('contracts') or []],(j or {}).get('total_supply'))
say('calls',n,'trouble',dict(bad),round(time.time()-t0),'s')
