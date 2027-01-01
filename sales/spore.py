"""Draws a Spore and brings it to life."""
import json,os,math,random
from collections import deque,Counter
from PIL import Image,ImageDraw,ImageFont
R=os.path.join(os.path.dirname(os.path.abspath(__file__)),"art")
D=json.load(open(os.path.join(R,"traits.json")));SHEET=Image.open(os.path.join(R,"all.png")).convert("RGB")
N=24;Z=20;F=40;FPS=12
TIERS=Counter(D['vals']['Strain'][t[0]] for t in D['t'])
PUFF={'Wild':(255,245,230),'Glowing':(190,255,90),'Golden':(255,226,110),'Ghost':(240,246,255),'Void':(150,105,235)}
def mix(a,b,k):return tuple(round(x+(y-x)*k) for x,y in zip(a,b))
def ramp(f,a,b,c,d):return 0 if f<a or f>=d else (f-a+1)/(b-a+1) if f<b else 1 if f<c else (d-f)/(d-c+1)
class Spore:
    def __init__(s,n):
        s.n=n;i=n-1;s.t={k:D['vals'][k][D['t'][i][j]] for j,k in enumerate(D['order'])};s.tier=s.t['Strain']
        im=SHEET.crop((i%50*24,i//50*24,i%50*24+24,i//50*24+24));s.g=[[im.getpixel((x,y)) for x in range(N)] for y in range(N)]
        s.bg=Counter(s.g[y][x] for y in range(N) for x in(0,23)).most_common(1)[0][0]
        # the body is the biggest connected shape. Anything loose is a drifting spore
        seen=set();parts=[]
        for y in range(N):
            for x in range(N):
                if (x,y) in seen or s.g[y][x]==s.bg:continue
                q=deque([(x,y)]);seen.add((x,y));c=[]
                while q:
                    a,b=q.popleft();c.append((a,b))
                    for u,v in((a+1,b),(a-1,b),(a,b+1),(a,b-1)):
                        if 0<=u<N and 0<=v<N and (u,v) not in seen and s.g[v][u]!=s.bg:seen.add((u,v));q.append((u,v))
                parts.append(c)
        parts.sort(key=len,reverse=True);s.body={p:s.g[p[1]][p[0]] for p in parts[0]};s.loose=[]
        for c in parts[1:]:
            if s.t['Extra']=='Halo' and min(y for _,y in c)<4:s.body.update({p:s.g[p[1]][p[0]] for p in c})
            else:s.loose+=[(x,y,s.g[y][x]) for x,y in c]
        s.skin=s.g[16][11] if s.t['Eyes']=='Visor' else s.g[15][11]
        r=random.Random(n);s.parts=[(r.uniform(2,21),r.uniform(6,12),r.uniform(-.25,.25),r.uniform(.45,.95),r.randint(0,7),r.choice([1,1,1,2])) for _ in range(16)]
    def face(s,b,f):
        e=s.t['Eyes'];eyes=[(x,y) for x in(8,9,14,15) for y in(14,15)];blink=f in(12,13,27,28)
        if e=='Visor':
            k=(f-10)%14
            for y in(14,15):
                x=7+k-(y-14)
                for d in(0,1):
                    if 7<=x+d<=16 and (x+d,y) in b and 10<=f<38:b[x+d,y]=(255,255,255)
            return
        dark=s.g[15][9] if e=='Dot' else (26,20,35)
        if s.tier=='Void':dark=(150,105,235)
        if e=='Sleepy':
            if 9<=f<30 and not blink: # wakes up for you
                for p in eyes:b[p]=(255,255,255)
                look=0 if f<18 else 1
                for x in(8,14):b[x+look,15]=(26,20,35)
            return
        if blink:
            for p in eyes:b[p]=s.skin
            for x in(8,9,14,15):b[x,15]=dark
        elif e=='Wide' and 16<=f<24: # looks the other way
            for p in eyes:b[p]=(255,255,255)
            for x in(8,14):b[x,15]=(26,20,35)
    def frame(s,f):
        T=s.tier;fx=ramp(f,7,11,32,38);bg=s.bg
        if T=='Void':bg=mix(bg,(18,10,34),fx)
        if T=='Glowing':bg=mix(bg,(24,40,30),.8*fx)
        if T=='Golden':bg=mix(bg,(120,70,20),.45*fx)
        if T=='Ghost':bg=mix(bg,(52,58,92),.7*fx)
        g=[[bg]*N for _ in range(N)]
        def put(x,y,c,k=1):
            x=math.floor(x);y=math.floor(y)
            if 0<=x<N and 0<=y<N:g[y][x]=mix(g[y][x],c,k)
        if T=='Void' and fx:
            r=random.Random(s.n)
            for i in range(14):
                x,y=r.randint(0,23),r.randint(0,22)
                if (f//3+i)%4:put(x,y,(214,190,255),fx*.8)
        if T=='Golden' and fx: # slow rays
            for y in range(N):
                for x in range(N):
                    a=math.atan2(y-12,x-11.5)/(2*math.pi)*10+f/F*2
                    if a%1<.5:put(x,y,(255,205,90),.33*fx)
        for x,y,c in s.loose:put(x+((1 if y%2 else -1) if math.sin(2*math.pi*f/F)>.5 else 0),(y-f*N/F)%N,c)
        for x,y,vx,vy,d,z in s.parts: # the puff
            k=f-8-d
            if 0<=k<20:
                for a in range(z):
                    for b in range(z):put(x+vx*k+a,y-vy*k+b,PUFF[T],min(1,(20-k)/8))
        # squash, pop, then a little dance. cap and body move apart, the neck fills the gap
        pose={4:(1,1),5:(2,2),6:(2,1),7:(1,0),8:(1,0),9:(0,0)}.get(f)
        if not pose:pose=(1,0) if 10<=f<36 and (f-10)%8 in(4,5) else (1,1) if 10<=f<36 and (f-10)%8 in(6,) else (0,0)
        by,cy=pose;tilt=0
        if 10<=f<36:tilt=[0,1,1,1,0,-1,-1,-1][((f-10)//1)%8]
        b=dict(s.body);s.face(b,f)
        if 8<=f<12 and T!='Void' and s.t['Extra']!='Bandage': # puffs its cheeks
            for x in range(9,15):
                for y in(17,18):
                    if (x,y) in b and s.t['Extra']!='Bandage' and max(b[x,y])<90:b[x,y]=s.skin
            for x in(11,12):
                for y in(17,18):b[x,y]=(26,20,35)
        solid=1-.42*fx*(.6+.4*math.sin(f/2)) if T=='Ghost' else 1
        if T=='Ghost' and fx>.5:h=round(math.sin((f-10)*math.pi/6));by=cy=1+h
        occ={}
        for(x,y),c in b.items():
            if y>13:occ[x,y+by]=c
        if by>cy:
            for x in range(N):
                if (x,14) in s.body:
                    for y in range(14+cy,14+by):occ[x,y]=s.g[13][x] if s.t['Eyes']=='Visor' else s.body[x,14] if x not in(8,9,14,15) else s.skin
        for(x,y),c in b.items():
            if y<=13:
                dx=tilt if y<5 else 0
                if y<2 and tilt:dx=tilt*1
                occ[x+dx,y+cy]=c
        if T=='Glowing' and fx: # aura
            p=.5+.5*math.sin(f*.8)
            for ring,k in((2,.22+.2*p),(1,.45+.35*p)):
                for y in range(N):
                    for x in range(N):
                        if (x,y) not in occ and any((x+u,y+v) in occ for u in range(-ring,ring+1) for v in range(-ring,ring+1) if abs(u)+abs(v)<=ring):put(x,y,(180,255,80),k*fx)
        for(x,y),c in occ.items():
            if T=='Golden' and 12<=f<36:
                w=(x+y)-((f-12)%12)*4.5
                if 0<=w<3:c=mix(c,(255,255,235),.75)
            if T=='Glowing' and fx and max(c)>150:c=mix(c,(225,255,140),.3*fx*(.5+.5*math.sin(f*.8)))
            put(x,y,c,solid)
        if T=='Void' and f in(9,10,17,24,25,31): # reality slips
            r=random.Random(f)
            for _ in range(4):
                y=r.randint(1,21);d=r.choice([-3,-2,2,3])
                for yy in(y,y+1):g[yy]=g[yy][-d:]+g[yy][:-d]
        return g
    def draw(s,f):
        im=Image.new('RGB',(N,N));im.putdata([c for r in s.frame(f) for c in r]);im=im.resize((N*Z,N*Z),0)
        return im
