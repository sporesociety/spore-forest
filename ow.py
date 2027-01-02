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

N={0:'?',1:'OrdWallet',2:'Satflow',3:'MagicEden',5:'Gamma',8:'OKX',9:'UniSat',10:'ord.net'}
j=get('/collections/trending');say('trending keys',{k:(v if not isinstance(v,(list,dict)) else type(v).__name__+str(len(v))) for k,v in j.items()},json.dumps(j.get('coverage'))[:500])
K=next(k for k,v in j.items() if isinstance(v,list) and v and isinstance(v[0],dict));say('first',json.dumps(j[K][0])[:900]);say('trending slugs',[x.get('slug') or (x.get('collection') or {}).get('slug') for x in j[K]])
for q in(dict(window='30d'),dict(window='7d'),dict(period='7d'),dict(limit=500)):
    z=get('/collections/trending',**q);say(q,(z or {}).get('window_start'),len((z or {}).get(K) or []))
for q in(dict(sort='volume'),dict(limit=5,sort='volume_total'),dict(order='volume_week'),dict(offset=100)):
    z=get('/collections',**q);say('/collections',q,[c.get('slug') for c in (z or {}).get('collections') or []][:6],len((z or {}).get('collections') or []))
tot=0
for s in('nodemonkes','omb','bitcoin-puppets','bitcoin-frogs','runestone','quantum_cats','bitcoin-wizards','ordinal-punks','bitcoinpunks','taproot-wizards'):
    R=[];b=None
    for _ in range(12):
        z=get(f'/collection/{s}/sales',**({'limit':1000}|({'before_height':b} if b else {})));l=(z or {}).get('sales') or [];R+=l
        if not l or not z.get('has_more') or now-l[-1]['block_timestamp']>100*86400:break
        b=l[-1]['block_height']
    d=lambda n:[x for x in R if now-x['block_timestamp']<n*86400]
    say(s,'7d',len(d(7)),'vol',round(sum(x['price_sats']/max(1,x['inscriptions_in_tx']) for x in d(7))/1e8,4),'30d',len(d(30)),'98d',len(d(98)),'| venues 30d',{N.get(k,k):v for k,v in Counter(x['marketplace'] for x in d(30)).most_common()},Counter(x['kind'] for x in d(98)).most_common(4),Counter(x['trade_type'] for x in d(98)).most_common(4),'same',sum(x['seller_address']==x['buyer_address'] for x in d(98)),'dups',len(d(98))-len({(x['txid'],x['inscription_id']) for x in d(98)}))
say(dict(st))
