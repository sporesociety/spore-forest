# little blips made from scratch, so there is no music licence to worry about
import wave,struct,math,random
BEAT=[(0,0),(1.7,2.1),(4.4,5.5),(5,6.3),(5.6,7.2),(7.7,9.6),(10,12.2)] # same beats as scene.html
def when(t):
    for (a,b),(c,d) in zip(BEAT,BEAT[1:]):
        if t<=d:return a+(c-a)*(t-b)/(d-b)
    return t
def make(path,n_red,right,dur=10,R=44100):
    b=[0.0]*int(R*dur);rnd=random.Random(3)
    def tone(t,f,l,a,k='sq',f2=None):
        i0=int(when(t)*R);N=int(l*R);ph=0
        for i in range(N):
            if i0+i>=len(b):break
            x=i/N;f0=f+((f2 or f)-f)*x;ph+=f0/R;s=(1 if ph%1<.5 else -1)*.55 if k=='sq' else math.sin(2*math.pi*ph)
            b[i0+i]+=s*a*(1-x)**2*min(1,i/60)
    for i,f in enumerate((262,330,392)):tone(.05+i*.11,f,.2,.16)
    k=0;t=2.1
    while t<5.5:
        p=(t-2.1)/3.4;tone(t,180+520*p+rnd.random()*40,.05,.11);t+=.085-.045*p;k+=1
    tone(5.55,740,.35,.18);tone(6.3,90,.7,.5,'sin',45)
    if right: tone(7.2,520,.8,.2,'sq',70);[tone(8.05+i*.1,f,.28,.17) for i,f in enumerate((392,494,587,784))]
    else: tone(7.2,220,.7,.2,'sq',520);[tone(8.05+i*.16,f,.3,.17) for i,f in enumerate((330,262))]
    for i,f in enumerate((262,392,523)):tone(9.7+i*.12,f,.5,.14)
    w=wave.open(path,'wb');w.setnchannels(1);w.setsampwidth(2);w.setframerate(R);w.writeframes(b''.join(struct.pack('<h',int(max(-1,min(1,s))*30000)) for s in b));w.close()
