# A test. Pulls public sales history so we can see whether the Spores can tell which collections will have buyers. Posts nothing.
import os,sys,time,json,gzip,hashlib,requests
K=os.environ['OPENSEA_API_KEY'].strip();N=int(os.environ.get('N') or 20);DAYS=100;PAGES=16
S=requests.Session();S.headers.update({'accept':'application/json','x-api-key':K});API='https://api.opensea.io/api/v2';calls=0;t0=time.time();log=[]
def say(*a):
    s=' '.join(map(str,a));print(s,flush=True);log.append(s)
def get(p,**q):
    global calls
    for i in range(6):
        calls+=1;time.sleep(.45)
        try:r=S.get(API+p,params={k:v for k,v in q.items() if v is not None},timeout=40)
        except requests.RequestException as e:time.sleep(5);continue
        if r.status_code==200:return r.json()
        if r.status_code in(429,500,502,503,504):time.sleep(8*(i+1));continue
        say('http',r.status_code,p,r.text[:160]);return None
    return None
h=lambda a:hashlib.sha1((a or '').lower().encode()).hexdigest()[:8]
now=int(time.time());C={}
# biggest by owners, not by recent volume, because recent volume would give the answer away
for order,want in(('num_owners',N),('market_cap',N//3)):
    nxt=None;got=0
    while got<want:
        j=get('/collections',chain='ethereum',order_by=order,limit=100,next=nxt)
        if not j:break
        L=j.get('collections') or []
        for c in L:
            if c.get('is_disabled') or not c.get('collection'):continue
            if c['collection'] not in C and got<want:C[c['collection']]={'slug':c['collection'],'name':c.get('name'),'cat':c.get('category'),'order':order,'rank':got};got+=1
        nxt=j.get('next')
        if not nxt or not L:break
    say(order,got)
out=[]
for i,(s,c) in enumerate(C.items()):
    if time.time()-t0>float(os.environ.get('MAXMIN') or 50)*60:say('time is up at',i);break
    d=get('/collections/'+s) or {};c.update(created=d.get('created_date'),supply=d.get('total_supply'),verified=d.get('safelist_status'),contracts=len(d.get('contracts') or []),fees=sum(f.get('fee',0) for f in d.get('fees') or [] if f.get('required')))
    nxt=None;E=[];capped=False
    for p in range(PAGES):
        j=get('/events/collection/'+s,event_type='sale',after=now-DAYS*86400,before=now,limit=50,next=nxt)
        if j is None:c['err']=1;break
        for e in j.get('asset_events') or []:
            try:
                y=e['payment'];E.append([int(e['event_timestamp']),round(int(y['quantity'])/10**int(y['decimals']),6),y.get('symbol'),h(e.get('buyer')),h(e.get('seller')),(e.get('nft') or {}).get('identifier','')[:12]])
            except Exception:c['bad']=c.get('bad',0)+1
        nxt=j.get('next')
        if not nxt:break
    else:capped=True
    c['capped']=capped;c['sales']=E;out.append(c)
    if i<12 or i%50==0:say(i,s,len(E),'capped' if capped else '',c['supply'],f'{calls} calls',round(time.time()-t0),'s')
say('done',len(out),'collections',sum(len(c['sales']) for c in out),'sales',calls,'calls')
json.dump({'now':now,'days':DAYS,'collections':out},gzip.open('nft-sales.json.gz','wt'));open('log.txt','w').write('\n'.join(log))
