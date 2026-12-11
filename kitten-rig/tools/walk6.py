import numpy as np, json, math, os, subprocess
from PIL import Image, ImageDraw
from walk import rig, IM, P, Tp, ang, place, GROUND, ik, W, H
N=40; BETA=0.60; L=300.0
def R(a): c,s=math.cos(a),math.sin(a); return np.array([[c,-s],[s,c]])
def rigid(n,jr,jn,da,cv):
    """rotate bone n by da about rest joint jr, move that joint to jn"""
    c,s=math.cos(da),math.sin(da); b=rig[str(n)]['bbox']
    a_,b_=c,s; c_=jr[0]-b[0]-(c*jn[0]+s*jn[1])
    d_,e_=-s,c; f_=jr[1]-b[1]-(-s*jn[0]+c*jn[1])
    cv.alpha_composite(IM[n].transform((W,H),Image.AFFINE,(a_,b_,c_,d_,e_,f_),resample=Image.BICUBIC))
A=np.array([365.,205.]); B=np.array([480.,192.]); C=np.array([600.,210.]); D=np.array([885.,245.])
DN=np.array([895.,265.]); NT=np.array([990.,185.]); HJ=np.array([1000.,188.]); JS=np.array([850.,270.])
HIP=P(14); SH=P(20); TAIL=P(9)
legs={'FR':(20,21,22,'front',+1,28,28,-30,0.00,46),'HL':(17,18,19,'hind',-1,55,30,40,0.25,52),
      'FL':(23,24,25,'front',+1,28,28,-30,0.50,46),'HR':(14,15,16,'hind',-1,55,30,40,0.75,52)}
TOES={'FR':28,'HL':27,'FL':29,'HR':26}

def ss(z): q=min(max(z,0.0),1.0); return q*q*(3-2*q)
def load(u):
    sv=u/BETA
    return 0.0 if sv>=1 else ss(sv/0.12)*(1-ss((sv-0.55)/0.4))
def spring(bmax,w=2*math.pi*3.5,z=0.4,lim=None):
    lim=lim if lim is not None else bmax*1.12
    x=0.0; v=0.0; dt=1/24/4; ser=[]
    for cyc in range(8):
        for f in range(N):
            if cyc==7: ser.append(x)
            for sub in range(4):
                tgt=bmax*load((f+sub/4)/N); a=w*w*(tgt-x)-2*z*w*v; v+=a*dt; x+=v*dt
                if x<0.0: x=0.0; v=max(v,0.0)      # hard stop: never bends backward
                if x>lim: x=lim; v=min(v,0.0)      # hard stop: never past the limit
    return ser
SER={'hind':spring(math.radians(55),lim=math.radians(62)),'front':spring(math.radians(45),lim=math.radians(52)),'tube':spring(math.radians(62),lim=math.radians(70)),'tubeH':spring(math.radians(78),lim=math.radians(90))}
LOG=[]
LOG_R=[]
TUBE={'FR','FL','HR','HL'}
PAWR=13.5
HXC=0.0
def render(f,spine=True):
    t=(f%N)/N; k=1.0 if spine else 0.0
    bob=5*math.sin(2*math.pi*2*t+0.6)
    thp=k*math.radians(2.0)*math.sin(2*math.pi*2*t+1.0)
    d1=k*math.radians(1.5)*math.sin(2*math.pi*2*t+0.4); d2=k*math.radians(1.4)*math.sin(2*math.pi*2*t-0.2); d3=k*math.radians(1.0)*math.sin(2*math.pi*2*t-0.8)
    t_rear=thp+d1; t_mid=d2; t_front=d3
    A2=A+np.array([0,bob]); B2=A2+R(t_rear)@(B-A); C2=B2+R(t_mid)@(C-B); D2=C2+R(t_front)@(D-C)
    cv=Image.new('RGBA',(W,H),(22,28,44,255)); d=ImageDraw.Draw(cv); v=L/(BETA*N)
    d.line([(0,698),(W,698)],fill=(90,100,120,255),width=2)
    for kk in range(-1,18):
        x=(kk*80-(f*v))%(W+80)-40; d.line([(x,692),(x,704)],fill=(120,130,150,255),width=2)
    # scapula slide per front leg phase (forward in swing, back in stance)
    def scap(off):
        u=(t-off)%1.0
        if u<BETA: s=1-2*(u/BETA)           # stance: shoulder moves back
        else: s=-1+2*((u-BETA)/(1-BETA))     # swing: forward
        s*=k
        pos=C2+R(t_front)@(JS-C); phi=t_front+math.radians(7)*s
        slide=R(t_front)@np.array([22.0*s,0.0])
        return pos+slide,phi
    def shoulder(off):
        p,phi=scap(off); return p+R(phi)@(SH-JS)
    def leg_tube(name):
        fe,ti,fo,kind,bend,_p,sw,xc,off,lift=legs[name]
        H0=(A2+R(thp)@(HIP-A)) if kind=='hind' else shoulder(off); hipx=HIP[0] if kind=='hind' else SH[0]
        l1=np.linalg.norm(Tp(fe)-P(fe)); l2=np.linalg.norm(Tp(ti)-P(ti)); lp=np.linalg.norm(Tp(fo)-P(fo))
        bser=SER['tubeH' if kind=='hind' else 'tube']; u=(t-off)%1.0
        xc=HXC if kind=='hind' else xc
        bat=lambda uu: bser[int(round(uu*N))%N]
        def stance_w(sv,bv):
            tip=np.array([hipx+xc+L/2+40.0-sv*L,GROUND-PAWR]); phi=math.radians(70)
            for _ in range(8):
                Wp=tip-lp*np.array([math.cos(phi),math.sin(phi)])
                K,kd=ik(H0,Wp,l1,l2,bend); phi=ang(Wp-K)-bv
            return Wp
        if u<BETA: Wp=stance_w(u/BETA,bat(u))
        else:
            sv=(u-BETA)/(1-BETA); we=stance_w(1.0,bat(BETA)); ws=stance_w(0.0,bat(0.0))
            Wp=we+(ws-we)*sv+np.array([0,-lift*math.sin(math.pi*sv)**0.8])
        K,kd=ik(H0,Wp,l1,l2,bend); thf=ang(Wp-K); phi=thf-bat(u)
        reach_err=float(np.linalg.norm((K+l2*np.array([math.cos(thf),math.sin(thf)]))-Wp)); LOG_R.append((f,u,reach_err,float(np.linalg.norm(Wp-H0)),l1+l2,name))
        el=math.degrees(abs(((ang(H0-K)-ang(Wp-K))+math.pi)%(2*math.pi)-math.pi))
        LOG.append((f,el,math.degrees(bat(u)),math.degrees(phi-thf),name))
        place(fe,H0,kd,cv); place(ti,K,thf,cv); place(fo,Wp,phi,cv)
    def leg(name):
        if name in TUBE: return leg_tube(name)
        fe,ti,fo,kind,bend,_p,sw,xc,off,lift=legs[name]; to=TOES[name]
        H0=(A2+R(thp)@(HIP-A)) if kind=='hind' else shoulder(off)
        hipx=HIP[0] if kind=='hind' else SH[0]
        l1=np.linalg.norm(Tp(fe)-P(fe)); l2=np.linalg.norm(Tp(ti)-P(ti))
        lf=np.linalg.norm(Tp(fo)-P(fo)); lt=np.linalg.norm(Tp(to)-P(to))
        a_td,a_end=(55.0,100.0) if kind=='hind' else (70.0,102.0)
        bser=SER[kind]; u=(t-off)%1.0
        bat=lambda uu: bser[int(round(uu*N))%N]
        def stance(sv,bv):
            xt=hipx+xc+L/2+0.6*(lf+lt)-sv*L
            al=math.radians(a_td+(a_end-a_td)*ss(sv)); ph=al-bv
            Jp=np.array([xt-lt*math.cos(ph),GROUND-lt*math.sin(ph)])
            return Jp-lf*np.array([math.cos(al),math.sin(al)]),al,ph
        if u<BETA:
            Ap,al,ph=stance(u/BETA,bat(u))
        else:
            sv=(u-BETA)/(1-BETA)
            ae,ale,_=stance(1.0,bat(BETA)); as_,als,_=stance(0.0,bat(0.0))
            Ap=ae+(as_-ae)*sv; Ap=Ap+np.array([0,-lift*math.sin(math.pi*sv)**0.8])
            al=ale+(als-ale)*ss(sv)+math.radians(sw)*math.sin(math.pi*sv); ph=al-bat(u)
        K,kd=ik(H0,Ap,l1,l2,bend); Jp=Ap+lf*np.array([math.cos(al),math.sin(al)])
        place(fe,H0,kd,cv); place(ti,K,ang(Ap-K),cv); place(fo,Ap,al,cv); place(to,Jp,ph,cv)
    leg('FL'); leg('HL')
    # tail from pelvis
    J=A2+R(thp)@(TAIL-A)
    for i,n in enumerate([9,10,11,12,13]):
        sway=math.radians(7)*math.sin(2*math.pi*t-0.7*i); a=ang(Tp(n)-P(n))+thp+sway
        place(n,J,a,cv); J=J+np.linalg.norm(Tp(n)-P(n))*np.array([math.cos(a),math.sin(a)])
    rigid(7,A,A2,t_rear,cv); rigid(6,B,B2,t_mid,cv); rigid(5,C,C2,t_front,cv)
    rigid(4,C,C2,t_front,cv); rigid(8,A,A2,thp,cv)
    DN2=C2+R(t_front)@(DN-C); t_neck=t_front*0.15
    rigid(2,DN,DN2,t_neck,cv)
    HJ2=DN2+R(t_neck)@(NT-DN); t_head=-t_front*0.2
    rigid(1,HJ,HJ2,t_head,cv)
    p,phi=scap(0.0); rigid(3,JS,p,phi,cv)
    leg('FR'); leg('HR')
    return cv.convert('RGB')
if __name__=='__main__':
    os.makedirs('walk6',exist_ok=True)
    for f in range(80): render(f).save(f'walk6/w{f:03d}.png')
    subprocess.run(['ffmpeg','-v','error','-y','-framerate','24','-i','walk6/w%03d.png','-c:v','libx264','-pix_fmt','yuv420p','-crf','20','walk6.mp4'],check=True)
    sh=Image.new('RGB',(416*4,235*3))
    for kk,f in enumerate(range(0,40,4)):
        im=Image.open(f'walk6/w{f:03d}.png').resize((416,235)); ImageDraw.Draw(im).text((6,6),f'frame {f}',fill=(255,255,0)); sh.paste(im,((kk%4)*416,(kk//4)*235))
    sh.save('walk6_sheet.png'); print('done')
    for nm in ('FR','FL','HR','HL'):
        L2=[r for r in LOG if r[0]<40 and r[4]==nm]; st=[r for r in LOG_R if r[0]<40 and r[1]<BETA and r[5]==nm]
        print(nm,'| reach %.0f of %.0f, err %.1f px | joint(elbow/knee) %.0f..%.0f deg | wrist/hock bend %.1f..%.1f deg'%(max(r[3] for r in st),st[0][4],max(r[2] for r in LOG_R if r[0]<40 and r[5]==nm),min(r[1] for r in L2),max(r[1] for r in L2),min(r[2] for r in L2),max(r[2] for r in L2)))
