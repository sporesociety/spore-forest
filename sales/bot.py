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
LINES={
 'Wild':['feels good man','feels damp man','he is so back','it is so over for the last guy','he told his mom he got a job','he has never paid rent and will not start now','comfy','he looked at the chart once. never again','ser he lives here now','few understand. he is not one of them','he was asleep for most of this','he has been standing in your kitchen since tuesday','he brought one sock and a dream','he thinks you are his dad now','no thoughts. only hat','he said gm and then nothing for six hours','he does not know what an eth is','he touched grass. he is from there','tfw you get picked and have to act normal about it','we told him it was a holiday','he left a wet patch and a note. the note was also wet','he has a plan. it is to sit down','he packed a sandwich. it was for the trip. it is gone','he asked if you have wifi and then a floor','his therapist is a log','he put it all on sitting still','please do not tap him','he did nothing and got picked. there is hope for us all','the last guy said take care of him. the last guy was crying','born to spore. forced to move'],
 'Glowing':['he is not radioactive. we asked him and he said no','he does not turn off. we tried','sleep is over for you','he is the night light now','we do not know why he glows. he does not know either','feels bright man','he was like this when we found him'],
 'Ghost':['he was already in your house. this is just paperwork','he went through the wall. there was a door','feels dead man','he is behind you. he means well','he has been dead for years and still has a better week than us','he tried to sign for it. the pen fell through'],
 'Golden':['he is insufferable now','he asked to speak to a manager. we do not have one','he only sits on the good log','feels expensive man','he is solid gold and still asked to borrow five dollars','he will mention it at dinner'],
 'Void':['we are so sorry','do not make eye contact','he already knew your address','feels nothing man','he was not for sale. and yet','he looked into the abyss and asked it to move over','the lights went out when we typed this']}
SAME=['they left together','he only came for one. we have all been there','they asked for one room. it is so over for the landlord','it is a sleepover now','ser this is a family now','the group chat is moving in','one guy did this. we are not going to ask']
MANY=['it is happening','we turned around for one second','it is quiet in here','nobody said goodbye','they took the good log','we are down bad on roommates','ser where did everyone go']
# The jokes above are used as they are. These two halves get put together: one thing he did, one thing we have to say about it
DID={
 'Wild':['he brought one wet sock','he has been staring at a wall since noon','he calls the fridge sir','he sleeps standing up','he is scared of the toaster','he owns one spoon and no bowl','he waves at parked cars','he showed up with a bag of dirt','he claps when the elevator opens','he says gm at midnight','he lost a staring contest to a potato','he pays rent in soil','he laughed at a meme from 2016','he wears the hat in the shower','he eats soup with a fork','he named the doormat kevin','he is on a call with a plant','he has 47 tabs open and they are all weather','he got lost in the hallway','he asked the moon for directions','he got a gym membership to sit down in','he replied to a spam email and made a friend','he is watching paint dry for the second time','he waits for the microwave like it is a bus','he brought his own puddle','he keeps one crumb for emergencies','he practiced saying hello and then hid','he put a tiny coat on a rock','he tipped the self checkout','he is two inches tall and has opinions'],
 'Glowing':['he lights up when he lies','he got asked to leave the cinema','moths follow him to work','he lost at hide and seek again','he reads under his own hat','he thinks the sun is copying him','he glows brighter when you look away'],
 'Ghost':['he knocks from the inside','he haunts one specific chair','he said boo and then said sorry','he waves and nobody waves back','he fell through the couch again','he is scared of the other ghosts','he moved your keys two inches'],
 'Golden':['he polishes himself at parties','he brought his own red carpet','he insured his hat','he calls us the staff','he bit himself to check','he only answers to sir','he tips in compliments about himself'],
 'Void':['he stands in the corner and the corner got bigger','he blinked and it was wednesday','the plants lean away from him','he said one word and the clocks stopped','he has no reflection and looks great','he whispered to the fridge and now it is empty'],
 'SAME':['they brought one suitcase and it is all hats','they are fighting over the window','they all want the same chair','they told the neighbors they are one guy in a coat','they split one sandwich','they are all called dave now','they started a club about nothing'],
 'MANY':['the hallway is empty','somebody took the kettle','the group chat went silent','they left one shoe','the log is lonely now','we found a goodbye note and it was wet','the couch still has their shape']}
HE=['feels good man','few understand','he calls it a strategy','he is very proud of this','we did not ask','he will not be taking questions','nobody knows why','it is so over','we are so back','this is his whole personality','he thinks this is normal','ser please','his mom is worried','we stopped asking','anyway','he is thriving','he is doing his best','it is a lifestyle','we support him','no further details']
THEY=['feels weird man','few understand','we did not ask','nobody knows why','it is so over','we are so back','ser please','anyway','this is fine','no further details','we are not crying']
def joke(kind,ready,state,rnd):
    """Never the same line twice. It also waits before using the same first half again."""
    used=state.setdefault('said',[]);was=set(used);did=DID[kind];tags=THEY if kind in('SAME','MANY') else HE
    fresh=[l for l in ready if l not in was]
    a=[p for u in used for p in did if u.startswith(p+'. ')][-(len(did)*3//4):];b=[t for u in used for t in tags if u.endswith('. '+t)][-6:]
    made=[f'{d}. {t}' for d in did if d not in a for t in tags if t not in b and f'{d}. {t}' not in was] or [f'{d}. {t}' for d in did for t in tags if f'{d}. {t}' not in was]
    l=rnd.choice(fresh if fresh and (not made or rnd.random()<.5) else made or ready);used.append(l);state['said']=used[-5000:];return l
def money(x):return f'${x:,.2f}' if x<1000 else f'${x:,.0f}'
def amount(s,eth):
    a=s['amount'];t=f'{a:.6f}'.rstrip('0').rstrip('.') if a<1 else f'{a:,.4f}'.rstrip('0').rstrip('.')
    usd=a*eth if s['symbol'] in('ETH','WETH') and eth else a if s['symbol'] in('USDC','USDT','DAI') else None
    return f"{t} {s['symbol']}"+(f' ({money(usd)})' if usd else ''),usd
    used=state.setdefault('said',[]);old=[l for l in used if l in pool][-(len(pool)-2):];l=rnd.choice([l for l in pool if l not in old]);used.append(l);state['said']=used[-150:];return l
def words(g,eth,state,rnd):
    if len(g)==1:
        s=g[0];tier=spore.Spore(s['id']).tier;a,_=amount(s,eth);name=f"Spore #{s['id']}" if tier=='Wild' else f"{tier} Spore #{s['id']}"
        return f"{name} just sold\n\n{a}\n\n{joke(tier,LINES[tier],state,rnd)} 🍄"
    ids=[f"#{s['id']}" for s in g];show=', '.join(ids[:8])+(f' and {len(ids)-8} more' if len(ids)>8 else '')
    usd=[amount(s,eth)[1] for s in g];total=f"\n\n{money(sum(usd))} for the lot" if all(u is not None for u in usd) else ''
    return f"{len(g)} Spores just sold\n\n{show}{total}\n\n{joke('SAME',SAME,state,rnd) if len({s['buyer'] for s in g})==1 else joke('MANY',MANY,state,rnd)} 🍄"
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
