import json,base64,random,subprocess,sys,os,http.server,threading,functools
from playwright.sync_api import sync_playwright
from sound import make as sound
H=os.path.dirname(os.path.abspath(__file__));FPS=30;DUR=11.8
def votes(v):
    b=base64.b64decode(v);return [b[i>>3]>>(i&7)&1 for i in range(2500)]
def usd(v):return f"${v/1e6:.1f}M" if v>=1e6 else f"${round(v/1e3):,}K"
HOOKS={
 'showed':lambda s,w:['We showed 2,500 Spores',f'a coin called ${s}',f'It said it was worth {w}'],
 'spot':lambda s,w:['Would you have','spotted this one?',f'${s} said it was worth {w}'],
 'answer':lambda s,w:['Yesterday we asked',f'about ${s}','Would it crash within a day?'],
 'worth':lambda s,w:['This coin said','it was worth '+w,f'2,500 Spores took a look at ${s}'],
}
def call(o):
    v=votes(o['v']);n=sum(v);many=n>1250;rnd=random.Random(o['t']);odd=[i+1 for i,x in enumerate(v) if bool(x)!=many];lone=bool(odd);star=rnd.choice(odd) if lone else rnd.randint(1,2500);g=o.get('gain') or 0
    hot=f'Up {g:,.0f}% today' if g>=15 else f'Down {-g:,.0f}% today' if g<=-15 else f'{usd(o["vol"])} traded today'
    return dict(kind='call',sym=o['sym'],v=v,right=True,star=star,open=rnd.randint(1,2500),lone=lone,many=many,hot=hot,hotbad=g<=-15,when=o['when'],drop=0,up='Answer tomorrow',seed=int(o['t']%2147483646)+1,foot='Follow to see the answer',end=[f'{n:,} said it will crash',f'Spore {star} is one of 2,500 NFTs'])
def scene(o):
    if o['kind']=='call':return call(o)
    if o['kind']=='spore':
        return dict(kind='spore',star=o['star'],hit=o['hit'],bad=o['bad'],clear=o['clear'],ok=o['ok'],v=[0]*2500,right=True,seed=1,end=[f"Spore {o['star']} is one of 2,500",'Every one is an NFT with its own brain'])
    v=votes(o['v']);said=sum(v)>1250;crashed=bool(o['y']);right=crashed==said;to=o['to'];gone=to is None;to=1 if gone else to;rnd=random.Random(o['t']);good=[i+1 for i,x in enumerate(v) if bool(x)==crashed];star=rnd.choice(good)
    # a big fall that isn't a full crash gets no verdict and no lecture. We show the number, and a Spore who said it would crash
    plain=not crashed and not gone and to<=.7 and sum(v)>0;n=sum(v)
    if plain:star=rnd.choice([i+1 for i,x in enumerate(v) if x])
    end=[f'Spore {star} got it right','Every Spore is an NFT with its own brain'] if right else [f'Spore {star} disagreed',f"{len(good):,} of them said it {'would' if crashed else 'wouldn’t'} crash"]
    if plain:end=[f'{n:,} said it would crash',f'Spore {star} is one of 2,500 NFTs']
    return dict(kind='coin',plain=plain,sym=o['sym'],v=v,right=right,missed=crashed and not said,drop=min(99,int(100*(1-to))) if to<.95 else 0,up='Crashed' if gone and crashed else f'Up {round(100*(to-1)):,}%' if to>=1.05 else 'Still standing',upbad=gone and crashed,note='' if plain else ('They called it.' if said and crashed else 'They missed this one.' if crashed else 'No crash. They got it wrong.' if said else 'No crash. They got it right.') if o.get('hook')=='answer' else '',hook=HOOKS[o.get('hook','showed')](o['sym'],usd(o['mc'])),star=star,end=end,seed=int(o['t']%2147483646)+1)
def strip(n):
    # the 40 pictures that make one Spore move, side by side. They come from the sales bot's folder. Without it he just stands still
    try:
        import io
        try:import PIL
        except ImportError:subprocess.run([sys.executable,'-m','pip','install','-q','Pillow'],check=True)
        from PIL import Image;sys.path.insert(0,os.path.join(H,'..','sales'));import spore
        s=spore.Spore(n);im=Image.new('RGB',(960,24))
        for f in range(40):x=Image.new('RGB',(24,24));x.putdata([c for r in s.frame(f) for c in r]);im.paste(x,(f*24,0))
        b=io.BytesIO();im.save(b,'PNG');return 'data:image/png;base64,'+base64.b64encode(b.getvalue()).decode()
    except Exception as e:print('the Spore stands still this time:',e);return None
def render(jobs,out,chrome=None):
    os.makedirs(out,exist_ok=True);h=functools.partial(http.server.SimpleHTTPRequestHandler,directory=H);http.server.SimpleHTTPRequestHandler.log_message=lambda *a:None;srv=http.server.ThreadingHTTPServer(('127.0.0.1',0),h);threading.Thread(target=srv.serve_forever,daemon=True).start()
    with sync_playwright() as p:
        b=p.chromium.launch(channel=chrome) if chrome else p.chromium.launch()
        for name,o in jobs:
            s=scene(o);s['strip']=strip(s['star']);g=b.new_page(viewport={'width':1080,'height':1920});g.goto(f'http://127.0.0.1:{srv.server_port}/scene.html');g.evaluate('s=>setup(s)',s);sound(f'{out}/{name}.wav',sum(s['v']),None if s.get('plain') else s['right'],DUR,s['kind'])
            f=subprocess.Popen(['ffmpeg','-v','error','-y','-f','image2pipe','-framerate',str(FPS),'-c:v','mjpeg','-i','-','-i',f'{out}/{name}.wav','-c:v','libx264','-preset','medium','-crf','20','-pix_fmt','yuv420p','-c:a','aac','-b:a','128k','-shortest','-movflags','+faststart',f'{out}/{name}.mp4'],stdin=subprocess.PIPE)
            for i in range(int(FPS*DUR)):
                d=g.evaluate("t=>{draw(t);return c.toDataURL('image/jpeg',.95)}",i/FPS);f.stdin.write(base64.b64decode(d.split(',')[1]))
            f.stdin.close();assert f.wait()==0;d=g.evaluate("()=>{still();return c.toDataURL('image/png')}");open(f'{out}/{name}.png','wb').write(base64.b64decode(d.split(',')[1]));os.remove(f'{out}/{name}.wav');g.close()
            # X shows videos in the feed, so its copy loses the empty space at the top and bottom that TikTok covers with buttons
            subprocess.run(['ffmpeg','-v','error','-y','-i',f'{out}/{name}.mp4','-vf','crop=1080:1500:0:150','-c:v','libx264','-preset','medium','-crf','20','-pix_fmt','yuv420p','-c:a','copy','-movflags','+faststart',f'{out}/{name}-x.mp4'],check=True)
        b.close()
    srv.shutdown()
