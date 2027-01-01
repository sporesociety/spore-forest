# little blips made from scratch, so there is no music licence to worry about
import wave,struct,math,random
# same clocks as scene.html
CLOCK={'call':[(0,0),(5.6,5.6),(7.4,5.601),(11.8,10)],'coin':[(0,0),(1.7,2.1),(4.4,5.5),(5,6.3),(5.6,7.2),(7.2,9.03),(9,9.031),(9.5,9.6),(11.8,12.2)],'spore':[(0,0),(1.7,2.1),(4.4,5.5),(5,6.3),(5.6,7.2),(7.7,9.6),(11.8,14.3)]}
def when(t,B):
    for (a,b),(c,d) in zip(B,B[1:]):
        if t<=d:return a+(c-a)*(t-b)/(d-b)
    return t
def make(path,n_red,right,dur=11.8,kind='coin',R=44100):
    B=CLOCK.get(kind,CLOCK['coin'])
    b=[0.0]*int(R*dur);rnd=random.Random(3)
    def tone(t,f,l,a,k='sq',f2=None):
        i0=int(when(t,B)*R);N=int(l*R);ph=0
        for i in range(N):
            if i0+i>=len(b):break
            x=i/N;f0=f+((f2 or f)-f)*x;ph+=f0/R;s=(1 if ph%1<.5 else -1)*.55 if k=='sq' else math.sin(2*math.pi*ph)
            b[i0+i]+=s*a*(1-x)**2*min(1,i/60)
    for i,f in enumerate((262,330,392)):tone(.05+i*.11,f,.2,.16)
    def vote(a,b):
        t=a
        while t<b:p=(t-a)/(b-a);tone(t,180+520*p+rnd.random()*40,.05,.09);t+=(.1-.05*p)*(b-a)/2.4
    if kind=='call':
        vote(1.9,4);tone(4.05,740,.35,.16)
        for i,f in enumerate((392,523)):tone(5+i*.12,f,.3,.15)
        tone(6.4,300,.5,.12,'sin',200);end=8.05
    elif kind=='spore':
        for a,f in((2.4,392),(6,523),(7.6,659)):tone(a,f,.4,.16)
        end=9.65
    else:
        vote(2.1,5.5);tone(5.55,740,.35,.16);tone(6.35,90,.7,.5,'sin',45);tone(7.2,520 if right else 220,.8,.2,'sq',70 if right else 520)
        for i,f in enumerate((392,523) if right is None else (392,494,587,784)):tone(8.1+i*.09,f,.28,.15)
        end=9.7
    for i,f in enumerate((262,392,523)):tone(end+i*.08,f,.5,.14)
    w=wave.open(path,'wb');w.setnchannels(1);w.setsampwidth(2);w.setframerate(R);w.writeframes(b''.join(struct.pack('<h',int(max(-1,min(1,s))*30000)) for s in b));w.close()
