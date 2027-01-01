"""The Spore robot. Once a day it looks at how its old posts did, picks a true story from the forest's own records,
makes a video of it and hands it to Buffer, which posts it to every account that's connected.

  python robot.py make   learn, pick, draw
  python robot.py send   hand it to Buffer
"""
import json,os,re,sys,time,random,subprocess,datetime as dt,urllib.request,urllib.error
from zoneinfo import ZoneInfo
H=os.path.dirname(os.path.abspath(__file__));D=os.environ.get('ROBOT_DIR','robot-data');FOREST=os.environ.get('FOREST_DIR','data')
KEY=os.environ.get('BUFFER_KEY','').strip();LIVE=os.environ.get('ROBOT_MODE','').strip().lower()=='on';API=os.environ.get('BUFFER_API','https://api.buffer.com');UP=os.environ.get('BUFFER_UPLOAD','https://uploads.buffer.com/uploads/url')
POST='mutation($i:CreatePostInput!){createPost(input:$i){__typename ... on PostActionSuccess{post{id}} ... on MutationError{message}}}'
MANGA=os.environ.get('MANGA_URL','https://raw.githubusercontent.com/'+os.environ.get('GITHUB_REPOSITORY','sporesociety/spore-forest')+'/main/manga');REELS=False # turn this on to put the coin videos on Instagram too
PAUSED={'tiktok'} # accounts that get nothing for now. Empty it with set() to start again
ET=ZoneInfo('America/New_York');now=time.time()
def load(p,d):
    try:return json.load(open(p))
    except Exception:return d
state=load(f'{D}/state.json',{'posts':[]})
def save():
    os.makedirs(D,exist_ok=True);json.dump(state,open(f'{D}/state.json','w'),indent=1)
def call(url,body,extra={}):
    r=urllib.request.Request(url,json.dumps(body).encode(),{'Authorization':'Bearer '+KEY,'Content-Type':'application/json','User-Agent':'spore-robot',**extra})
    try:return json.load(urllib.request.urlopen(r,timeout=90))
    except urllib.error.HTTPError as e:raise RuntimeError(f'Buffer said {e.code}: {e.read()[:300].decode(errors="replace")}')
def gql(q,v=None):
    j=call(API,{'query':q,'variables':v or {}})
    if j.get('errors'):raise RuntimeError('Buffer: '+'; '.join(e.get('message','?') for e in j['errors']))
    return j['data']
def channels():
    out=[]
    for o in gql('query{account{organizations{id}}}')['account']['organizations']:
        for c in gql('query($o:OrganizationId!){channels(input:{organizationId:$o}){id name service}}',{'o':o['id']})['channels']:out.append({**c,'org':o['id']})
    return out
# ---------- learning. Every post is compared with what is normal for its own account, so a big account can't drown out a small one
VIEW=('views','impressions','reach','plays');LOVE={'reactions':8,'likes':8,'comments':20,'shares':25,'reposts':25,'saves':20,'bookmarks':20}
def points(ms):
    m={str(x.get('type','')).lower():float(x.get('value') or 0) for x in ms or []};return max([m.get(k,0) for k in VIEW]+[0])+sum(m.get(k,0)*w for k,w in LOVE.items() if not(k=='likes' and 'reactions' in m))
def learn():
    mine={i:p for p in state['posts'] for i in p.get('ids',{}).values()}
    for c in channels():
        try:e=gql('query($o:OrganizationId!,$c:[ChannelId!]){posts(first:50,input:{organizationId:$o,filter:{status:[sent],channelIds:$c}}){edges{node{id metrics{type value}}}}}',{'o':c['org'],'c':[c['id']]})['posts']['edges'] or []
        except Exception as x:print('no numbers for',c['service'],x);continue
        for n in e:
            p=mine.get(n['node']['id'])
            if p and n['node'].get('metrics'):p.setdefault('score',{})[c['id']]=round(points(n['node']['metrics']),1)
def grades():
    by={}
    old=[p for p in state['posts'] if p.get('score') and now-p['t']>36*3600]
    for p in old:
        for c,s in p['score'].items():by.setdefault(c,[]).append(s)
    mid={c:sorted(v)[len(v)//2] for c,v in by.items()};out=[]
    for p in old:
        r=[min(4,s/mid[c]) for c,s in p['score'].items() if mid[c]>0]
        if r:out.append((p,sum(r)/len(r)))
    return out
def choose(lever,options,g):
    # try everything at first, then lean towards what works, and never stop trying the others now and then
    best=None
    for o in options:
        s=[x for p,x in g if p.get(lever)==o];n=len(s);mean=(sum(s)+1.0*2)/(n+2);draw=random.gauss(mean,.8/(n+1)**.5)
        if best is None or draw>best[0]:best=(draw,o)
    return best[1]
# ---------- picking a story. Only true ones, only clean names
NAME=re.compile(r'^[A-Za-z][A-Za-z0-9]{1,11}$')
BAD=re.compile(r'nig|fag|jew|hitl|nazi|kkk|rape|porn|sex|cum|tit|dick|cock|puss|fuck|shit|bitch|slut|whore|retard|tard|cunt|anal|anus|epst|diddy|trump|melan|barron|biden|kamala|obama|elon|musk|putin|zelen|netan|israel|gaza|palest|hamas|allah|jesus|muham|kirk|charli|luigi|kill|murder|suicid|death|dead|terror|isis|jihad|drug|cocain|heroin|meth|kanye|vance|xi$|rip|mrbeast|beast|swift|drake|ronaldo|messi|bieber|rogan|tate|zuck|bezos|altman|saylor|vitalik|kardash|rihan|eminem|snoop',re.I)
def clean(o):return NAME.match(o['sym']) and not BAD.search(o['sym']) and 15e3<=o['mc']<=20e6
def stories():
    seen={p.get('key') for p in state['posts']};syms={p.get('sym','').lower() for p in state['posts'][-60:]};out={'called':[],'wrong':[]};L={}
    for o in load(f'{H}/first.json',[])+load(f'{FOREST}/stories.json',[]):L[o['a']+str(o['t'])]=o
    for k,o in L.items():
        if k in seen or not o.get('to') or not o.get('v') or not clean(o) or o['sym'].lower() in syms:continue
        said=o['share']>.5;age=(now-o['t']/1e3)/86400
        if age>45:continue
        if o['y'] and o['share']>=.85 and o['to']<=.1:kind='called'
        elif said and o['share']>=.6 and not o['y'] and o['to']>=.95:kind='wrong'
        elif not said and o['y'] and o['share']<=.4 and o['to']<=.1:kind='wrong'
        else:continue
        fresh=1/(1+age/3);out[kind].append((o['mc']**.35*(.3+fresh)*(.5+abs(o['share']-.5)),{**o,'kind':kind,'key':k}))
    return {k:[o for _,o in sorted(v,key=lambda x:-x[0])] for k,v in out.items()}
def a_spore():
    l=load(f'{FOREST}/public.json',{}).get('league') or {};bad,ok=l.get('bad',0),l.get('ok',0)
    if bad<50 or ok<50:return None
    used={p.get('star') for p in state['posts'] if p['kind']=='spore'};r=sorted(((l['hit'][i]/bad+l['clear'][i]/ok,i+1) for i in range(2500) if i+1 not in used),reverse=True)[:60];s=random.choice(r)[1]
    return {'kind':'spore','key':f'spore{s}-{int(now)}','star':s,'hit':l['hit'][s-1],'clear':l['clear'][s-1],'bad':bad,'ok':ok,'t':int(now*1e3)}
def pick(g,today=()):
    S=stories();last=[p['kind'] for p in state['posts'][-9:]];sp=a_spore();can=[k for k in('called','wrong') if S[k]]+(['spore'] if sp else [])
    if not can:return None
    # honesty first: about one post in five is one they got wrong, close to how often it really happens. Every ninth or so is just about a Spore, the rest are coins
    if not state['posts'] and 'called' in can:return S['called'][0] # open with a good one
    due=[k for k,n in(('wrong',4),('spore',8)) if k in can and len(last)>=n and k not in last[-n:]];coins=[k for k in can if k=='called'] or [k for k in can if k!='spore']
    kind=due[0] if due else choose('kind',[k for k in coins if k not in today] or coins or can,g)
    if kind=='wrong' and last[-1:]==['wrong'] and 'called' in can:kind='called'
    return sp if kind=='spore' else random.choice(S[kind][:4])
# ---------- today's coin. The busiest coins right now, a real vote from all 2,500 Spores, and the answer a day later
SKIP=re.compile(r'^(w?(eth|btc|sol|bnb|tao|avax|ton)|.{0,4}btc|qbnb|usd.*|.*usd|dai|eurc?|usdt0?|cbeth|wsteth|steth|jitosol|xrp|trx.*|doge|link|uni|aave|gold|xaut?|paxg|w?(spy|qqq|tsla|nvda|aapl|googl|amzn|meta|msft|mstr|coin|hood|crcl|pltr|amd|nflx|ewy)(x|c|on|b)?)$',re.I)
def forest(*a):
    try:
        r=subprocess.run(['node',f'{H}/today.mjs',*map(str,a)],capture_output=True,text=True,timeout=420);l=[x for x in r.stdout.splitlines() if x.startswith('@@')]
        if not l:print('the forest did not answer',a[0],r.stderr[-300:]);return None
        return json.loads(l[-1][2:])
    except Exception as e:print('the forest did not answer',a[0],e);return None
def live_call():
    syms={p.get('sym','').lower() for p in state['posts'][-40:]};seen={p.get('a') for p in state['posts']};L=[]
    for c in forest('list') or []:
        s=c['sym'].strip();g=c['gain']
        # real trading in both directions, enough in the pot, a clean name, and nothing that already crashed today
        if not clean({'sym':s,'mc':1e6}) or SKIP.match(s) or re.match(r'^[A-Z]{2,5}[cx]$',s) or s.lower() in syms or c['a'] in seen or not 3e5<=c['mc']<=1e8 or c['liq']<3e4 or c['vol']<1.5e5 or c['vol']>c['liq']*300 or c['h1']<20 or c['s1']<c['h1']*.15 or g<-65:continue
        L.append((c['vol']**.5*(1+min(3,abs(g)/150)),c))
    L.sort(key=lambda x:-x[0]);print('busy coins:',', '.join(c['sym'] for _,c in L[:8]) or 'none');V=[]
    for h,c in L[:4]:
        v=forest('vote',c['chain'],c['a'])
        if v and v['price']>0:V.append((h*(1.6 if v['yes']>1250 else 1)*(1.3-abs(v['yes']/2500-.5)),v))
    if not V:return None
    o=max(V,key=lambda x:x[0])[1];return {**o,'sym':o['sym'].strip(),'kind':'call','key':o['a']+str(o['t']),'when':'Voted '+dt.datetime.fromtimestamp(o['t']/1e3,ET).strftime('%b %-d at %-I:%M %p')}
def answer():
    for p in reversed(state['posts'][-12:]):
        c=p.get('live')
        if not c or p.get('answered') or not 20<=(now-c['t']/1e3)/3600<=60:continue
        k=forest('check',p['chain'],c['a'],c['price'],c['liq'])
        if not k:print('no answer yet for',p['sym']);continue
        p['answered']=True;return {'kind':'answer','key':'answer'+p['key'],'sym':p['sym'],'chain':p['chain'],**c,**k,'hook':'answer'}
# ---------- words
def usd(v):return f'${v/1e6:.1f}M' if v>=1e6 else f'${round(v/1e3):,}K'
def words(o,sc):
    r=random.Random(o['t']);n=sum(sc['v'])
    if o['kind']=='call':
        g=o['gain'];s=o['sym'];top=f"${s} is up {g:,.0f}% in a day" if g>=15 else f"${s} is down {-g:,.0f}% in a day" if g<=-15 else f"{usd(o['vol'])} of ${s} was traded in a day";mid=f"{n:,} of our 2,500 Spores say it will crash within a day" if n>1250 else f"Only {n:,} of our 2,500 Spores say it will crash within a day. That doesn't make it safe" if n else "None of our 2,500 Spores say it will crash within a day. That doesn't make it safe"
        return f"{top}\n\n{mid}\n\n{r.choice(['Do you agree with them?','Are they right?','What do you think?'])} Answer tomorrow at 6",f"Will ${s} crash? 2,500 Spores vote"
    if o['kind']=='answer':
        s=o['sym'];e=f"It's down {sc['drop']}%" if sc['drop'] else 'It crashed' if sc['upbad'] else "It's "+sc['up'].lower() if sc['up'].startswith('Up') else "It's still standing"
        return f"Yesterday {n:,} of our 2,500 Spores said ${s} would crash within a day\n\n{e}\n\n{sc['note']+' ' if sc['note'] else ''}Next coin tomorrow at 9",f"Did ${s} crash? The Spores' answer"
    if o['kind']=='spore':
        a=[f"Meet Spore {o['star']}\n\nIt caught {o['hit']:,} of {o['bad']:,} coins that crashed and cleared {o['clear']:,} of {o['ok']:,} that didn't crash\n\nSomebody owns this one",f"Spore {o['star']} takes its job seriously\n\n{o['hit']:,} crashes caught so far this season\n\nEvery Spore has its own brain and its own record"];t=r.choice(a);return t,f"Meet Spore {o['star']} | 2,500 NFTs that vote on coins"
    s,d,w=o['sym'],sc['drop'],usd(o['mc'])
    if sc['right']:a=[f"${s} said it was worth {w}\n\n{n:,} of 2,500 Spores said crash\n\nOne day later it was down {d}%",f"{n:,} of 2,500 Spores didn't like the smell of ${s}\n\nA day later it was down {d}%",f"The Spores looked at ${s} and {n:,} of them voted crash\n\nDown {d}% the next day"]
    elif sc['missed']:a=[f"The Spores missed this one\n\nOnly {n:,} of 2,500 said ${s} would crash and it fell {d}%\n\nThey study every miss",f"We got ${s} wrong\n\nIt fell {d}% and only {n:,} Spores saw it coming\n\nWe show the bad calls too"]
    else:
        e=sc['up'].lower() if sc['up'].startswith('Up') else 'still standing';a=[f"The Spores got this one wrong\n\n{n:,} of 2,500 said ${s} would crash\n\nA day later it was {e}",f"False alarm on ${s}\n\n{n:,} Spores said crash and it was {e} the next day\n\nWe show the bad calls too"]
    return r.choice(a),(f"2,500 Spores vote on ${s}" if sc['right'] else f"The Spores got ${s} wrong")
# three sets of hashtags for three kinds of people. The robot tries them all, then leans towards whichever brings the most people in
CHAIN={'solana':'#solana','base':'#base','ethereum':'#ethereum','bsc':'#bnbchain','ink':'#ink','robinhood':'#robinhoodchain','ton':'#ton'}
SETS={
 'traders':{'long':'#crypto #memecoin #cryptok #nft','short':'#memecoins','chain':True},
 'careful':{'long':'#crypto #memecoin #cryptosafety #learncrypto #cryptok','short':'#memecoins #cryptosafety'},
 'makers':{'long':'#pixelart #nft #ai #machinelearning #crypto','short':'#pixelart #NFT'}}
def tags(p,service):
    a=SETS.get(p.get('tags')) or SETS['traders'];c=CHAIN.get(p.get('chain'),'') if a.get('chain') else ''
    if service in('twitter','x'):return f"{a['short']} {c}".strip()
    if service=='youtube':return '#Shorts '+' '.join(a['long'].split()[:2])
    if service in('threads','facebook'):return ''
    if service in('bluesky','mastodon'):return a['short']
    return f"{a['long']} {c}".strip() # TikTok and Instagram, five at most
FOOT={'twitter':'Research only. Not advice.','x':'Research only. Not advice.','threads':'Research only. Not advice.','bluesky':''}
def caption(p,service):return '\n\n'.join(x for x in(p['text']+' 🍄',FOOT.get(service,'Free to use at sporesociety.xyz\nResearch only. Not advice.'),tags(p,service)) if x)
# ---------- the two steps
def make():
    from make import render,scene,HOOKS
    if KEY:
        try:learn()
        except Exception as e:print('could not read the numbers today:',e)
    g=grades();today=dt.datetime.now(ET).date().isoformat();mine=[p for p in state['posts'] if p.get('day')==today]
    if today<'2026-12-31':print('the coin videos start on Dec 31');save();return
    # two a day, one for the morning and one for the evening, never the same coin
    for slot,hours in(('am',[9]),('pm',[18])):
        if any(p.get('slot')==slot for p in mine):print('already made the',slot,'one');continue
        o=(live_call() if slot=='am' else answer()) or pick(g,[p['kind'] for p in mine])
        if not o:print('no story worth telling for the',slot);continue
        if o['kind'] in('called','wrong'):o['hook']=choose('hook',list(HOOKS),g)
        hour=choose('hour',hours,g);tagset=choose('tags',['traders','careful'] if o['kind']!='spore' else ['makers','traders'],g);sc=scene(o);text,title=words(o,sc);name=f"{today}-{o['kind']}-{o.get('sym') or o['star']}";render([(name,o)],f'{D}/media',os.environ.get('CHROME'))
        p={'day':today,'slot':slot,'t':int(now),'key':o['key'],'kind':o['kind'],'sym':o.get('sym',''),'star':sc['star'],'hook':o.get('hook'),'hour':hour,'tags':tagset,'chain':o.get('chain'),'name':name,'text':text,'title':title,'a':o.get('a'),'ids':{}}
        if o['kind']=='call':p['live']={k:o[k] for k in('a','t','v','price','liq','mc')}
        state['posts'].append(p);mine.append(p);save();print('made',name,'|',text.replace('\n',' '))
    state['posts']=state['posts'][-600:];keep={p['name'] for p in state['posts'][-8:]}
    for f in os.listdir(f'{D}/media'):
        if f.rsplit('.',1)[0].removesuffix('-x') not in keep:os.remove(f'{D}/media/{f}')
    state['learned']={l:{str(k):round(sum(v)/len(v),2) for k,v in ((k,[x for p,x in g if p.get(l)==k]) for k in {p.get(l) for p,_ in g}) if v} for l in('kind','hook','hour','tags')}
    save()
def send():
    if KEY:
        try:manga()
        except Exception as e:print('PROBLEM with the manga:',e)
    todo=[p for p in state['posts'] if p.get('day')==dt.datetime.now(ET).date().isoformat() and p.get('slot') and not p.get('ids')]
    if not todo:print('nothing to send');return
    if not KEY:print('No Buffer key yet, so the videos were only saved here.');return
    bad=[p['name'] for p in todo if not send_one(p)]
    if bad:sys.exit('could not post '+', '.join(bad))
# ---------- the manga. One strip a day on Instagram, in the order captions.json has them. Each account keeps its own place in the list
def manga():
    base=os.path.join(H,'..','manga');L=load(f'{base}/captions.json',[]);done=state.setdefault('manga',[]);now_=dt.datetime.now(ET);day=now_.date().isoformat()
    if not L:return
    due=now_.replace(hour=9,minute=random.randint(0,12),second=0,microsecond=0)
    if due<now_+dt.timedelta(minutes=15):due=now_+dt.timedelta(minutes=20)
    C=[(('x' if c['service'].lower()=='twitter' else c['service'].lower()),c['id']) for c in channels()]
    for s in('instagram',): # add 'x' here to put the strips on X as well
        ch=next((i for n,i in C if n==s),None)
        if not ch:print('manga:',s,'is not connected in Buffer yet');continue
        if any(d['day']==day and d['on']==s for d in done):print('manga: already sent one to',s,'today');continue
        used={d['file'] for d in done if d['on']==s};left=[m for m in L if m['file'] not in used and os.path.exists(f"{base}/{m['file']}")]
        if not left:print('manga: no strips left for',s+', add more to the manga folder');continue
        m=left[0];tags=m['tags'] if s=='instagram' else m['tags'].split()[0]+' #webcomic'
        v={'text':m['text'].replace(' 🍄','')+' 🍄\n\n'+tags,'channelId':ch,'schedulingType':'automatic','mode':'customScheduled','dueAt':due.astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z'),'assets':[{'image':{'url':f"{MANGA}/{m['file']}",'metadata':{'altText':m['alt']}}}]}
        if s=='instagram':v['metadata']={'instagram':{'type':'post','shouldShareToFeed':True}}
        if not LIVE:v['saveToDraft']=True
        try:
            r=gql(POST,{'i':v})['createPost']
            if not r.get('post'):raise RuntimeError(r.get('message','refused'))
        except Exception as e:print('PROBLEM with the manga on',s+':',e);continue
        done.append({'file':m['file'],'day':day,'on':s,'id':r['post']['id']});save();print('manga:',m['file'],'scheduled' if LIVE else 'saved as a draft','on',s,'for',due.strftime('%-I:%M%p ET'),'|',len(left)-1,'left')
def send_one(p):
    due=dt.datetime.now(ET).replace(hour=p['hour'],minute=random.randint(0,12),second=0,microsecond=0)
    if due<dt.datetime.now(ET)+dt.timedelta(minutes=15):due=dt.datetime.now(ET)+dt.timedelta(minutes=20)
    base=f"{os.environ['MEDIA_URL'].rstrip('/')}/{p['name']}";asset={};ok=0;C=channels();print('accounts:',', '.join(c['service'] for c in C) or 'none connected')
    X=[c for c in C if c['service'].lower() in('twitter','x')]
    if len(X)>1: # the sales bot has its own X page. Coin videos only go to the X account this robot already knows
        known={i for q in state['posts'] for i in q.get('ids',{})};C=[c for c in C if c not in X or c['id'] in known]
        if not any(c in C for c in X):print('PROBLEM: two X accounts and neither has been used before, so X was skipped')
    for c in C:
        if c['service'].lower()=='instagram' and not REELS:continue # Instagram is just for the manga
        if c['service'].lower() in PAUSED:print('paused, skipping',c['service']);continue
        s=c['service'].lower();cut='-x' if s in('twitter','x') and os.path.exists(f"{D}/media/{p['name']}-x.mp4") else '';key=(c['org'],cut)
        try:
            if key not in asset:
                a=call(UP,{'url':base+cut+'.mp4','metadata':{'filename':p['name']+cut+'.mp4','organizationId':c['org']}},{'Prefer':'wait=60'});i,w=a['id'],5
                while a.get('status')=='processing' and w<=80:
                    time.sleep(w if API.startswith('https') else 0);w*=2;e=gql('query($i:AssetsInput!){assets(input:$i){edges{node{id status}}}}',{'i':{'organizationId':c['org'],'ids':[i]}})['assets']['edges'];a=next((n['node'] for n in e if n['node']['id']==i),a)
                if a.get('status') not in(None,'ready'):raise RuntimeError('video is '+str(a.get('status')))
                asset[key]=i
            v={'text':caption(p,s),'channelId':c['id'],'schedulingType':'automatic','mode':'customScheduled','dueAt':due.astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z'),'assets':[{'video':{'id':asset[key]}}]}
            if s=='instagram':v['metadata']={'instagram':{'type':'reel','shouldShareToFeed':True}}
            if s=='youtube':v['metadata']={'youtube':{'title':p['title'][:100],'categoryId':'24','privacy':'public','madeForKids':False}}
            if not LIVE:v['saveToDraft']=True
            # on X the link goes in a reply underneath, because X shows posts with links to fewer people
            if s in('twitter','x') and p.get('a'):v['metadata']={'twitter':{'thread':[{'text':v['text'],'assets':v['assets']},{'text':f"Check any coin free. Paste it in and 2,500 Spores vote\n\nhttps://sporesociety.xyz/sniff.html?s=3#{p['a']}"}]}}
            r=gql(POST,{'i':v})['createPost']
            if not r.get('post') and 'twitter' in v.get('metadata',{}):print('X would not take the reply, sending it without:',r.get('message'));v.pop('metadata');r=gql(POST,{'i':v})['createPost']
            if not r.get('post'):raise RuntimeError(r.get('message','refused'))
            p['ids'][c['id']]=r['post']['id'];ok+=1;print(('scheduled' if LIVE else 'saved as a draft'),'on',s,'for',due.strftime('%-I:%M%p ET'))
        except Exception as e:print('PROBLEM on',s+':',e)
    save()
    return ok>0 or not C
if __name__=='__main__':sys.path.insert(0,H);{'make':make,'send':send}[sys.argv[1]]()
