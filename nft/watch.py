# The Spores watch the NFT market. Once a day this reads every sale OpenSea knows about, lets 2,500 small decision trees learn from it,
# and seals their guesses before anyone knows the answer. A week later it opens them and keeps score. It posts nothing.
import os,sys,time,json,gzip,hashlib,subprocess,threading,datetime as dt
from collections import defaultdict,Counter
from concurrent.futures import ThreadPoolExecutor
import requests,numpy as np
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
KEY=os.environ['OPENSEA_API_KEY'].strip();MEM=os.environ.get('MEM','memory');API=os.environ.get('API','https://api.opensea.io/api/v2')
KEEP=int(os.environ.get('KEEP') or 200);BACK=int(os.environ.get('BACK') or 98);MAXMIN=float(os.environ.get('MAXMIN') or 300);TREES=int(os.environ.get('TREES') or 2500);WORKERS=int(os.environ.get('WORKERS') or 2);PUSH=os.environ.get('PUSH','1')=='1'
DAY=86400;t0=time.time();now=int(os.environ.get('NOW') or time.time());today=now//DAY;lock=threading.Lock();stat=Counter()
iso=lambda d:dt.datetime.fromtimestamp(d*DAY,dt.timezone.utc).strftime('%Y-%m-%d')
def say(*a):print(f'[{(time.time()-t0)/60:5.1f}m]',*a,flush=True)
# ---- sealing. The repo is public, so what the Spores guess stays locked until we choose to show it
box=AESGCM(hashlib.sha256(b'spores-watch-the-market|'+KEY.encode()).digest())
def seal(name,o):
    n=os.urandom(12);p=f'{MEM}/{name}';open(p+'.tmp','wb').write(n+box.encrypt(n,gzip.compress(json.dumps(o,separators=(',',':')).encode(),6),name.encode()));os.replace(p+'.tmp',p)
def unseal(name,miss=None):
    p=f'{MEM}/{name}'
    if not os.path.exists(p):return miss
    b=open(p,'rb').read();return json.loads(gzip.decompress(box.decrypt(b[:12],b[12:],name.encode())))
def save(msg):
    if not PUSH:return
    g=lambda *a:subprocess.run(['git','-C',MEM,*a],check=True,stdout=subprocess.DEVNULL)
    g('add','-A');g('checkout','-q','--orphan','next');g('commit','-qm',msg,'--allow-empty');g('push','-qf','origin','next:nft-data');g('branch','-M','nft-data');say('saved:',msg)
# ---- reading OpenSea
loc=threading.local()
def get(path,**q):
    s=getattr(loc,'s',None)
    if s is None:s=loc.s=requests.Session();s.headers.update({'accept':'application/json','x-api-key':KEY})
    for i in range(8):
        stat['calls']+=1
        try:r=s.get(API+path,params={k:v for k,v in q.items() if v is not None},timeout=40)
        except requests.RequestException:time.sleep(4*(i+1));continue
        if r.status_code==200:return r.json()
        stat[r.status_code]+=1
        if r.status_code==404:return None
        time.sleep(min(60,6*(i+1)))
    raise RuntimeError(f'OpenSea did not answer {path} ({r.status_code if "r" in dir() else "network"})')
h=lambda a:hashlib.sha1((a or '').lower().encode()).hexdigest()[:8]
# one whole day, an hour at a time. A day is only kept if every page of it arrived
def pull(d):
    seen=set();rows=defaultdict(list);chain={};tot=Counter()
    for hr in range(24):
        a=d*DAY+hr*3600;nx=None
        while True:
            j=get('/events',event_type='sale',after=a-1,before=a+3600,limit=200,next=nx)
            if j is None:raise RuntimeError('no page')
            for e in j.get('asset_events') or []:
                n=e.get('nft') or {};s=n.get('collection');ts=int(e['event_timestamp']);c=e.get('chain')
                if not s or not(a<=ts<a+3600):continue
                k=(e.get('transaction'),n.get('contract'),n.get('identifier'),e.get('buyer'),ts)
                if k in seen:continue
                seen.add(k);tot[c]+=1
                if n.get('token_standard')=='erc1155':continue
                y=e.get('payment') or {}
                try:pr=int(y['quantity'])/10**int(y['decimals'])
                except Exception:stat['nopay']+=1;continue
                if pr<=0 or e.get('buyer')==e.get('seller'):continue
                chain[s]=c;rows[s].append([ts-d*DAY,float(f'{pr:.5g}'),y.get('symbol'),h(e.get('buyer')),h(e.get('seller')),str(n.get('identifier') or '')[-10:]])
            nx=j.get('next')
            if not nx:break
    big={s:len(r) for s,r in rows.items() if len(r)>1500}
    return dict(day=iso(d),all=dict(tot),big=big,chain={s:c for s,c in chain.items() if s not in big},sales={s:r for s,r in rows.items() if s not in big})
# ---- Bitcoin. OpenSea has none, so these come from Ordinals Wallet, which reads every marketplace's sales off the chain. No key needed
OW=os.environ.get('OW','https://turbo.ordinalswallet.com')
def ow(path,**q):
    s=getattr(loc,'o',None)
    if s is None:s=loc.o=requests.Session();s.headers.update({'accept':'application/json','x-ow-client':'spore-society-study'})
    for i in range(6):
        try:r=s.get(OW+path,params=q,timeout=40)
        except requests.RequestException:time.sleep(4*(i+1));continue
        stat['btc calls']+=1;time.sleep(float(os.environ.get('OWWAIT') or .3))
        if r.status_code==200:return r.json()
        if r.status_code==404:return None
        time.sleep(min(60,8*(i+1)))
    raise RuntimeError('Ordinals Wallet did not answer '+path)
def bitcoin():
    M=unseal('btc.bin') or dict(upto=0,known=[],dead={},sales={});T=today*DAY
    if M['upto']>=T:return
    new={x['collection']['slug'] for x in (ow('/collections/trending') or {}).get('items') or [] if x.get('collection')}
    if not M['known'] or today%7==0:
        for o in range(0,int(os.environ.get('OWLIST') or 2000),100):
            l=(ow('/collections',offset=o) or {}).get('collections') or [];new|={c['slug'] for c in l}
            if not l:break
    todo=sorted((set(M['known'])|{s for s in new if M['dead'].get(s,0)<today-6 and not s.startswith('zz-')}));S={}
    for s in todo:
        old=M['sales'].get(s) or [];cut=max(T-(BACK+2)*DAY,(M['upto']-3*DAY) if old else 0);R=[];b=None
        for _ in range(60):
            j=ow(f'/collection/{s}/sales',**dict(dict(limit=1000) if s in M['known'] or b else dict(limit=100),**({'before_height':b} if b else {})))
            l=(j or {}).get('sales') or [];R+=l
            if not l or not j.get('has_more') or l[-1]['block_timestamp']<cut or (b and l[-1]['block_height']>=b):break
            b=l[-1]['block_height']
        rows={x[6]:x for x in old if x[0]<cut and x[0]>=T-KEEP*DAY}
        for x in R:
            p=x.get('price_sats') or 0
            if p<=0 or not cut<=x['block_timestamp']<T or x.get('seller_address')==x.get('buyer_address'):continue
            k=h(x['txid']+x['inscription_id'])+h(x['inscription_id']);rows[k]=[x['block_timestamp'],float(f"{p/1e8/max(1,x.get('inscriptions_in_tx') or 1):.5g}"),'BTC',h(x['buyer_address']),h(x['seller_address']),x.get('kind')=='bid_fill',k]
        if rows:S[s]=sorted(rows.values())
        else:M['dead'][s]=today
    seal('btc.bin',dict(upto=T,known=sorted(S),dead=M['dead'],sales=S));n=sum(map(len,S.values()));say('bitcoin collections',len(S),'sales',n);return True
# ---- what a Spore looks at
SAME={'WETH':'ETH','BETH':'ETH','WAPE':'APE','WRON':'RON','WPOL':'POL','WMATIC':'POL','MATIC':'POL','USDC.e':'USDC','WSOL':'SOL','WMON':'MON','WBNB':'BNB','WAVAX':'AVAX','WHYPE':'HYPE'}
def load(days):
    S=defaultdict(list);CH={}
    for d in days:
        o=unseal(f'sales-{iso(d)}.bin');CH.update(o['chain'])
        for s,r in o['sales'].items():
            S[s]+=[(d*DAY+t,p,SAME.get(y,y),b,l,y[:1]=='W' or y=='BETH',i) for t,p,y,b,l,i in r]
    B=unseal('btc.bin');btc=bool(B) and B['upto']>=(days[-1]+1)*DAY
    if btc:
        for s,r in B['sales'].items():
            r=[tuple(x) for x in r if days[0]*DAY<=x[0]<(days[-1]+1)*DAY]
            if r:S['btc:'+s]=r;CH['btc:'+s]='bitcoin'
    for s,r in S.items():
        r.sort();cur=Counter(x[2] for x in r).most_common(1)[0][0];S[s]=[x for x in r if x[2]==cur]
    return S,CH,btc
def mood(S,CH,T):
    c=Counter()
    for s,r in S.items():
        for x in r:
            if T-28*DAY<=x[0]<T:
                for g in('*',CH[s]):c[g,'a' if x[0]>=T-7*DAY else 'b']+=1
    return lambda g:float(np.log((c[g,'a']+10)/(c[g,'b']/3+10)))
def look(r,T,first,ch,m):
    P=[x for x in r if T-63*DAY<=x[0]<T]
    if not P or first>T-21*DAY or len(P)<3 or len({x[0]//DAY for x in P})<3:return None
    n=lambda d:sum(x[0]>=T-d*DAY for x in P);L=[x for x in P if x[0]>=T-28*DAY];md=lambda a:float(np.median([x[1] for x in a])) if a else None
    lst=[x[1] for x in P[-30:]];ref=float(np.percentile(lst,25));p28=md(L);p7=md([x for x in P if x[0]>=T-7*DAY]);old=md([x for x in P if x[0]<T-28*DAY]);b=[x[3] for x in L];N=-99.
    f=[n(1),n(3),n(7),n(14),n(28),len(P),(T-P[-1][0])/DAY,len(set(b)),len({x[4] for x in L}),max(Counter(b).values())/len(b) if b else N,len(set(b)&{x[4] for x in L})/max(1,len(set(b))),len({x[0]//DAY for x in L}),
       len({int((T-1-x[0])//(7*DAY)) for x in L}),np.log10(p28) if p28 else N,np.log(p7/p28) if p7 and p28 else N,np.log(p28/old) if p28 and old else N,np.log(np.percentile(lst,75)/ref),sum(x[1]<=1.3*ref and x[0]>=T-28*DAY for x in P),sum(x[1]<=1.3*ref and x[0]>=T-7*DAY for x in P),
       np.mean([x[5] for x in L]) if L else N,np.log1p(sum(x[1] for x in L)),min(90,(T-first)/DAY),{'ethereum':0,'solana':1,'base':2,'polygon':3,'ape_chain':4,'ronin':5,'robinhood':6,'bitcoin':8}.get(ch,7),m('*'),m(ch),n(7)/max(1,n(28)/4)]
    return [float(v) for v in f],ref
NAMES='n1 n3 n7 n14 n28 n63 since buyers sellers top both days weeks price mv mv2 spread low low7 offers vol age chain market chainmood pace'.split()
QS=('near7','near3','busier')
def truth(r,T,ref,n7):
    F=[x for x in r if T<=x[0]<T+7*DAY];nr=lambda d:sum(x[0]<T+d*DAY and .7*ref<=x[1]<=1.3*ref for x in F);return dict(near7=int(nr(7)>0),near3=int(nr(3)>0),busier=int(len(F)>n7),n=len(F),near=nr(7))
def table(S,CH,first,T,ans):
    m=mood(S,CH,T);K=[];X=[];Y=[]
    for s,r in S.items():
        g=look(r,T,first[s],CH[s],m)
        if g:K.append((s,g[1]));X.append(g[0]);Y.append([truth(r,T,g[1],g[0][2])[q] for q in QS] if ans else None)
    return K,np.array(X),Y
# the simple guess the Spores have to beat: one number, one cut
def rule(Xa,ya,Xb,cols):
    best=(0,None)
    for c in cols:
        for z in np.unique(np.quantile(Xa[:,c],np.linspace(.02,.98,49))):
            for up in(1,0):
                a=(((Xa[:,c]>=z)==up)==ya).mean()
                if a>best[0]:best=(a,(c,z,up))
    c,z,up=best[1];return ((Xb[:,c]>=z)==up).astype(int)
def grow(X,y,n,seed):
    from sklearn.ensemble import RandomForestClassifier
    return RandomForestClassifier(n,min_samples_leaf=6,max_features=.35,n_jobs=-1,random_state=seed).fit(X,y)
def main():
    os.makedirs(MEM,exist_ok=True)
    for f in sorted(os.listdir(MEM)):
        if f.endswith('.bin'):unseal(f);break # a wrong key stops here, before anything is written
    have=lambda d:os.path.exists(f'{MEM}/sales-{iso(d)}.bin')
    want=[d for d in range(today-1,today-BACK-1,-1) if not have(d)];say('days to read',len(want));left=list(want);done=[0]
    def work(_):
        while True:
            with lock:
                if not left or time.time()-t0>MAXMIN*60:return
                d=left.pop(0)
            try:o=pull(d)
            except Exception as e:say(iso(d),'skipped, will try again next time:',type(e).__name__,str(e)[:90]);stat['skipped']+=1;continue
            with lock:
                seal(f'sales-{iso(d)}.bin',o);done[0]+=1;say(iso(d),'sales',sum(o['all'].values()),'collections',len(o['sales']),'calls',stat['calls'],{k:v for k,v in stat.items() if k!='calls'})
                if done[0]%8==0:save('Market days')
    with ThreadPoolExecutor(WORKERS) as ex:list(ex.map(work,range(WORKERS)))
    try:
        if bitcoin():save('Bitcoin')
    except Exception as e:say('bitcoin skipped, will try again next time:',type(e).__name__,str(e)[:120])
    for f in os.listdir(MEM):
        if f.startswith('sales-') and f[6:16]<iso(today-KEEP):os.remove(f'{MEM}/{f}')
    if done[0]:save('Market days')
    run=[];d=today-1
    while have(d):run.append(d);d-=1
    run=run[::-1];say('days in a row',len(run))
    score=json.load(open(f'{MEM}/score.json')) if os.path.exists(f'{MEM}/score.json') else {'calls':{},'results':{},'exam':{}}
    if len(run)<91:say('not enough days yet to learn from');return
    S,CH,btc=load(run);T=today*DAY;start=run[0]*DAY;first={s:r[0][0] if r[0][0]>=start+3*DAY else start-90*DAY for s,r in S.items()}
    say('collections',len(S),'sales',sum(map(len,S.values())))
    # open old guesses
    for f in sorted(os.listdir(MEM)):
        if not f.startswith('calls-'):continue
        d=f[6:16];c0=int(dt.datetime.fromisoformat(d+'T00:00+00:00').timestamp())
        if d in score['results'] or c0+7*DAY>T:continue
        o=unseal(f)
        if not btc and any(s.startswith('btc:') for s in o['c']):say(d,'waits for bitcoin');continue
        res={};top=set(o['top']);det={}
        for s,c in o['c'].items():det[s]=truth(S.get(s,[]),c0,c['ref'],c['n7'])
        for g,ks in(('all',list(o['c'])),('top',[s for s in o['c'] if s in top]),('btc',[s for s in o['c'] if s.startswith('btc:')])):
            if not ks:continue
           
            for i,q in enumerate(QS):
                y=[det[s][q] for s in ks];v=[int(o['c'][s]['v'][i]>TREES/2) for s in ks];b=[o['c'][s]['r'][i] for s in ks];res[f'{g}.{q}']=dict(n=len(ks),spores=round(float(np.mean(np.equal(v,y))),4),simple=round(float(np.mean(np.equal(b,y))),4),yes=round(float(np.mean(y)),4))
        score['results'][d]=res;seal(f'answers-{d}.bin',det);say('opened',d,res)
    if iso(today) in score['calls']:say('already guessed today');return
    # learn from every finished week, then an honest exam on the newest one
    W=[];k=7
    while T-k*DAY-63*DAY>=start or k==7:W.append(T-k*DAY);k+=7
    tb=[table(S,CH,first,w,True) for w in W];say('weeks to learn from',len(W),'rows',[len(t[0]) for t in tb])
    cols=[NAMES.index(c) for c in('n7','n28','since','low','low7','pace','days')];K,X,_=table(S,CH,first,T,False);vol=X[:,NAMES.index('vol')];eth=[i for i,(s,_) in enumerate(K) if CH[s]=='ethereum'];top=[K[i][0] for i in sorted(eth,key=lambda i:-vol[i])[:100]]
    ex={};out={s:dict(ref=round(r,8),n7=int(X[i][2]),v=[],r=[]) for i,(s,r) in enumerate(K)};votes={}
    for i,q in enumerate(QS):
        Y=[np.array([y[i] for y in t[2]]) for t in tb]
        if len(tb)>1:
            Xa=np.vstack([t[1] for t in tb[1:]]);ya=np.concatenate(Y[1:]);p=grow(Xa,ya,800,1).predict_proba(tb[0][1])[:,1];b=rule(Xa,ya,tb[0][1],cols);y=Y[0];v0=tb[0][1][:,NAMES.index('vol')];ts=np.zeros(len(y),bool);e0=[j for j,(s,_) in enumerate(tb[0][0]) if CH[s]=='ethereum'];ts[sorted(e0,key=lambda j:-v0[j])[:100]]=True
            bt=np.array([CH[s]=='bitcoin' for s,_ in tb[0][0]])
            for g,m in(('all',np.ones(len(y),bool)),('top',ts),('btc',bt)):
                if not m.any():continue
                ex[f'{g}.{q}']=dict(n=int(m.sum()),spores=round(float(((p[m]>.5)==y[m]).mean()),4),simple=round(float((b[m]==y[m]).mean()),4),yes=round(float(y[m].mean()),4))
        Xa=np.vstack([t[1] for t in tb]);ya=np.concatenate(Y);F=grow(Xa,ya,TREES,2);V=np.array([t.predict_proba(X.astype(np.float32))[:,1]>.5 for t in F.estimators_]);b=rule(Xa,ya,X,cols)
        for j,(s,_) in enumerate(K):out[s]['v'].append(int(V[:,j].sum()));out[s]['r'].append(int(b[j]))
        votes[q]={s:np.packbits(V[:,j]).tobytes().hex() for j,(s,_) in enumerate(K) if s in set(top) or s.startswith('btc:')};say('learned',q,{a:c for a,c in ex.items() if a.endswith(q)})
    # the real floor right now, for the ones people know
    for s in top:
        try:j=get(f'/collections/{s}/stats');out[s]['floor']=[j['total'].get('floor_price'),j['total'].get('floor_price_symbol')]
        except Exception:stat['nofloor']+=1
    o=dict(t=T,made=int(time.time()),trees=TREES,weeks=len(W),top=top,c=out,votes=votes);seal(f'calls-{iso(today)}.bin',o)
    score['exam'][iso(today)]=ex;score['calls'][iso(today)]=dict(made=dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),collections=len(out),weeks_learned=len(W),seal=hashlib.sha256(json.dumps(o,sort_keys=True).encode()).hexdigest());score['market']=dict(days=len(run),collections=len(S),sales=sum(map(len,S.values())),chains=Counter(CH.values()))
    json.dump(score,open(f'{MEM}/score.json','w'),indent=1);save('Guesses sealed');say('sealed',len(out),'guesses',dict(stat))
main()
