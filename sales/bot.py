"""The Spore sales bot. Looks for new sales of the collection on OpenSea and posts each one to its own X account,
through Buffer, which is free.

It only posts when the repository variable SALES_MODE is "on". Otherwise it prints what it would have said.
Sales are never dropped: when many land at once, they share one post.
"""
import os,json,time,random,io,sys,base64,datetime as dt
from zoneinfo import ZoneInfo
import requests
from PIL import Image
import spore
HANDLE='sporesalebot' # the sales page on X, without the @
HANDLE=(os.environ.get('SALES_X') or HANDLE).strip().lstrip('@').lower()
COLLECTION='sporesociety';CONTRACT='0x68db909176a70304fa4e37b6e3aa66da94afd149'
DAY_MAX=int(os.environ.get('DAY_MAX') or 30) # most posts in a day. X and Buffer both have limits
RUN_MAX=3                                   # most posts in one go, so a busy hour doesn't look like spam
LIVE=(os.environ.get('SALES_MODE') or '').strip().lower()=='on'
HERE=os.path.dirname(os.path.abspath(__file__));STATE=os.environ.get('STATE') or os.path.join(HERE,'state.json')
OS_API=os.environ.get('OS_API') or 'https://api.opensea.io/api/v2'
API=os.environ.get('BUFFER_API') or 'https://api.buffer.com';UP=os.environ.get('BUFFER_UPLOAD') or 'https://uploads.buffer.com/uploads'
# ---------- words
LINES={'Wild':['he has moved out','new place. same hat','he packed light','somebody has to water him now','he did not ask who you are','he says hi. he did not say hi','rent is due','he brought nothing','he is standing in your hallway','please be normal around him','he has chosen a corner','he was asleep for most of this','he wants to know where the soil is','the paperwork was damp'],
 'Glowing':['you will not need a lamp','he does not turn off','do not ask why he is glowing','he was like this when we found him','sleep will be difficult'],
 'Ghost':['technically he was already in your house','he went through the wall','he does not need a key','you may not see him for a while','he is behind you. he means well'],
 'Golden':['he is insufferable now','he asked for a bigger room','he would like to speak to a manager','he does not carry cash'],
 'Void':['we are so sorry','do not make eye contact','he was not for sale. and yet','he already knew your address']}
SAME=['they left together','somebody has a bigger house now','they asked for one room','all in the same car']
MANY=['nobody said goodbye','they took the good chairs','it is quiet in here','we counted twice','busy morning. could be any time of day']
def money(x):return f'${x:,.2f}' if x<1000 else f'${x:,.0f}'
def amount(s,eth):
    a=s['amount'];t=f'{a:.6f}'.rstrip('0').rstrip('.') if a<1 else f'{a:,.4f}'.rstrip('0').rstrip('.')
    usd=a*eth if s['symbol'] in('ETH','WETH') and eth else a if s['symbol'] in('USDC','USDT','DAI') else None
    return f"{t} {s['symbol']}"+(f' ({money(usd)})' if usd else ''),usd
def pick(pool,state,rnd):
    used=state.setdefault('said',[]);free=[l for l in pool if l not in used[-10:]] or pool;l=rnd.choice(free);used.append(l);state['said']=used[-40:];return l
def words(g,eth,state,rnd):
    if len(g)==1:
        s=g[0];tier=spore.Spore(s['id']).tier;a,_=amount(s,eth);name=f"Spore #{s['id']}" if tier=='Wild' else f"{tier} Spore #{s['id']}"
        return f"{name} just sold\n\n{a}\n\n{pick(LINES[tier],state,rnd)} 🍄"
    ids=[f"#{s['id']}" for s in g];show=', '.join(ids[:8])+(f' and {len(ids)-8} more' if len(ids)>8 else '')
    usd=[amount(s,eth)[1] for s in g];total=f"\n\n{money(sum(usd))} for the lot" if all(u is not None for u in usd) else ''
    return f"{len(g)} Spores just sold\n\n{show}{total}\n\n{pick(SAME if len({s['buyer'] for s in g})==1 else MANY,state,rnd)} 🍄"
# ---------- the moving picture
SEQ=[0,4,5,6,7,0,0,0]+list(range(8,40))
def gif(ids):
    ids=ids[:9];n=len(ids);cols=1 if n==1 else 2 if n<=4 else 3;rows=-(-n//cols);T=480 if n==1 else 360 if n<=4 else 264
    S=[spore.Spore(i) for i in ids];F=[]
    for f in SEQ:
        im=Image.new('RGB',(cols*T,rows*T),(27,20,36))
        for k,s in enumerate(S):
            r=k//cols;left=(cols*T-(n-r*cols)*T)//2 if r==rows-1 and n%cols else 0
            im.paste(s.draw(f).resize((T,T),Image.NEAREST if T==480 else Image.LANCZOS),(left+k%cols*T,r*T))
        F.append(im)
    strip=Image.new('RGB',(F[0].width,F[0].height*3))
    for i,f in enumerate((0,12,24)):strip.paste(F[f],(0,i*F[0].height))
    p=strip.quantize(200,dither=0);Q=[x.quantize(palette=p,dither=0) for x in F];b=io.BytesIO();Q[0].save(b,'GIF',save_all=True,append_images=Q[1:],duration=80,loop=0,optimize=True);return b.getvalue()
# ---------- OpenSea
def sales(since):
    key=(os.environ.get('OPENSEA_API_KEY') or '').strip()
    if not key:sys.exit('There is no OpenSea key yet. Add the secret OPENSEA_API_KEY.')
    H={'accept':'application/json','x-api-key':key};out=[];nxt=None
    for _ in range(5):
        try:r=requests.get(f'{OS_API}/events/collection/{COLLECTION}',headers=H,timeout=40,params={k:v for k,v in {'event_type':'sale','after':since,'limit':50,'next':nxt}.items() if v})
        except requests.RequestException as x:sys.exit(f'Could not reach OpenSea, will try again next time. {type(x).__name__}')
        if r.status_code!=200:sys.exit(f'OpenSea said {r.status_code}: {r.text[:200]}')
        j=r.json();out+=j.get('asset_events') or [];nxt=j.get('next')
        if not nxt:break
    S=[]
    for e in out:
        try:
            n=e.get('nft') or {};p=e.get('payment') or {};i=int(n['identifier'])
            if e.get('event_type','sale')!='sale' or not 1<=i<=2500 or (n.get('contract') or CONTRACT).lower()!=CONTRACT:continue
            a=int(p['quantity'])/10**int(p['decimals'])
            if a<=0 or (e.get('buyer') or '1').lower()==(e.get('seller') or '2').lower():continue # gifts and people selling to themselves
            S.append({'key':f"{e.get('transaction')}-{i}",'id':i,'t':int(e['event_timestamp']),'tx':e.get('transaction'),'buyer':(e.get('buyer') or '').lower(),'amount':a,'symbol':p.get('symbol') or 'ETH'})
        except (KeyError,TypeError,ValueError) as x:print('skipped one sale I could not read:',type(x).__name__,x)
    return sorted({s['key']:s for s in S}.values(),key=lambda s:s['t'])
def eth_price():
    try:return float(requests.get(os.environ.get('PRICE_URL') or 'https://api.coinbase.com/v2/prices/ETH-USD/spot',timeout=15).json()['data']['amount'])
    except Exception:return None
def group(S,room):
    """One post per buyer. If that's still too many, the last post takes everyone who's left."""
    G={}
    for s in S:G.setdefault(s['buyer'] or s['key'],[]).append(s)
    G=list(G.values());room=max(1,room)
    return G if len(G)<=room else G[:room-1]+[[s for g in G[room-1:] for s in g]]
# ---------- Buffer, which puts it on X for free
def call(url,**k):
    r=requests.post(url,timeout=90,headers={'Authorization':'Bearer '+os.environ.get('BUFFER_KEY','').strip(),'User-Agent':'spore-sales',**k.pop('headers',{})},**k)
    if r.status_code>=300:raise RuntimeError(f'Buffer said {r.status_code}: {r.text[:300]}')
    return r.json()
def gql(q,v=None):
    j=call(API,json={'query':q,'variables':v or {}})
    if j.get('errors'):raise RuntimeError('Buffer: '+'; '.join(e.get('message','?') for e in j['errors']))
    return j['data']
def page(st):
    """Finds the sales page in Buffer by its exact name, so nothing can land on the main account by mistake."""
    if not HANDLE:raise RuntimeError('The sales page has no name yet. Fill in HANDLE at the top of bot.py.')
    p=st.get('page') or {}
    if p.get('handle')==HANDLE:return p
    names=[]
    for o in gql('query{account{organizations{id}}}')['account']['organizations']:
        for c in gql('query($o:OrganizationId!){channels(input:{organizationId:$o}){id name service}}',{'o':o['id']})['channels']:
            n=(c.get('name') or '').strip().lstrip('@').lower();names.append(c['service']+' '+n)
            if c['service'].lower() in('twitter','x') and n==HANDLE:st['page']={'handle':HANDLE,'id':c['id'],'org':o['id']};return st['page']
    raise RuntimeError(f'@{HANDLE} is not connected in Buffer. Connected now: '+(', '.join(names) or 'nothing'))
class Unsure(Exception):pass
def post(text,media,st,draft=False):
    p=page(st);b64=lambda t:base64.b64encode(t.encode()).decode()
    a=call(UP,data=media,headers={'Tus-Resumable':'1.0.0','Content-Type':'application/offset+octet-stream','Upload-Length':str(len(media)),'Upload-Metadata':f"filename {b64('spore.gif')},organizationId {b64(p['org'])}"})
    w=3
    while a.get('status')=='processing' and w<=48:
        time.sleep(w if API.startswith('https') else 0);w*=2;e=gql('query($i:AssetsInput!){assets(input:$i){edges{node{id status}}}}',{'i':{'organizationId':p['org'],'ids':[a['id']]}})['assets']['edges'];a=next((n['node'] for n in e if n['node']['id']==a['id']),a)
    if a.get('status') not in(None,'ready'):raise RuntimeError('the picture is '+str(a['status']))
    v={'text':text,'channelId':p['id'],'schedulingType':'automatic','mode':'addToQueue' if draft else 'shareNow','assets':[{'image':{'id':a['id']}}]}
    if draft:v['saveToDraft']=True
    try:r=gql('mutation($i:CreatePostInput!){createPost(input:$i){__typename ... on PostActionSuccess{post{id}} ... on MutationError{message}}}',{'i':v})['createPost']
    except requests.RequestException as x:raise Unsure(type(x).__name__) # it may have gone out, so never send it twice
    if not r.get('post'):st.pop('page',None);raise RuntimeError('Buffer refused it: '+str(r.get('message')))
    return r['post']['id']
# ---------- go
def main():
    now=int(time.time());day=dt.datetime.now(ZoneInfo('America/New_York')).date().isoformat()
    try:st=json.load(open(STATE))
    except FileNotFoundError:st={}
    def save():json.dump(st,open(STATE,'w'),indent=1)
    if not LIVE: # a practice run: show the last few sales and change nothing
        S=sales(now-3*86400)[-4:];eth=eth_price();print(f'Practice run. Nothing is posted. {len(S)} recent sales as examples:\n')
        for i,g in enumerate(group(S,3)):
            print(words(g,eth,st,random.Random(i)),'\n'+'-'*30);open(f'practice-{i+1}.gif','wb').write(gif([s['id'] for s in g]))
        if S and os.environ.get('GITHUB_EVENT_NAME')=='workflow_dispatch': # started by hand: leave the newest one in Buffer as a draft to look at
            try:post(words(S[-1:],eth,st,random.Random()),gif([S[-1]['id']]),st,True);print('Saved one as a draft in Buffer. It is not posted.')
            except (Exception,Unsure) as e:sys.exit(f'The sales were fine but Buffer was not. {e}')
        return
    if 'since' not in st:st.update(since=now,seen=[],day=day,count=0);save();print('First run. Watching for sales from now on.');return
    if st.get('day')!=day:st.update(day=day,count=0)
    seen=set(st['seen']);S=[s for s in sales(max(st['since']-3600,now-7*86400)) if s['key'] not in seen and s['t']>=st.get('start',st['since'])]
    st.setdefault('start',st['since'])
    if not S:print('No new sales.');return
    left=DAY_MAX-st['count']
    if left<=0:print(f'{len(S)} sales waiting. The daily limit is reached, so they go out together tomorrow.');return
    eth=eth_price();rnd=random.Random()
    for g in group(S,min(RUN_MAX,left)):
        text=words(g,eth,st,rnd)
        try:i=post(text,gif([s['id'] for s in g]),st)
        except Unsure as e:i=f'maybe ({e})'
        except Exception as e:save();sys.exit(f'Could not post, will try again next time. {e}')
        st['seen']=(st['seen']+[s['key'] for s in g])[-3000:];st['count']+=1;save();print('posted',i,'|',text.replace('\n',' '));time.sleep(3)
    st['since']=max(st['since'],max(s['t'] for s in S));save()
if __name__=='__main__':main()
