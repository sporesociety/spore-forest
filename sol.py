import os,time,requests
S=requests.Session();S.headers.update({'x-api-key':os.environ['OPENSEA_API_KEY'].strip()});now=int(time.time());L=[]
def say(*a):
    L.append(' '.join(map(str,a)));print(L[-1]);open('log.txt','w').write('\n'.join(L))
for o,m in(('mad-lads','mad_lads'),('okay-bears','okay_bears'),('claynosaurz','claynosaurz'),('smb-gen2-solana','solana_monkey_business'),('degenerate-ape-academy','degenerate_ape_academy'),('galactic-geckos-solana','galactic_geckos')):
    for d in(7,):
        a=now-d*86400;E=[];nx=None
        while True:
            j=S.get('https://api.opensea.io/api/v2/events/collection/'+o,params={k:v for k,v in dict(event_type='sale',after=a,limit=200,next=nx).items() if v},timeout=40).json();E+=j.get('asset_events') or [];nx=j.get('next')
            if not nx:break
            time.sleep(.4)
        M=[];off=0
        while True:
            r=requests.get(f'https://api-mainnet.magiceden.dev/v2/collections/{m}/activities',params=dict(offset=off,limit=500),timeout=40)
            if r.status_code!=200:say('me',r.status_code,r.text[:100]);break
            j=r.json();M+=j;off+=500
            if len(j)<500 or j[-1]['blockTime']<a or off>=15000:break
            time.sleep(.6)
        B=[x for x in M if x['type']=='buyNow' and x['blockTime']>=a];tx={e.get('transaction') for e in E};mt={x['signature'] for x in B}
        say(o,'7d | OpenSea',len(E),'| Magic Eden',len(B),'| in both',len(tx&mt),'| reach',round((now-(M[-1]['blockTime'] if M else now))/86400,1),'d',{x['type'] for x in M[:500]},{x.get('source') for x in B})
