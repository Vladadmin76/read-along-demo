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
    def leg(name):
        fe,ti,fo,kind,bend,phs,sw,xc,off,lift=legs[name]
        H0=(A2+R(thp)@(HIP-A)) if kind=='hind' else shoulder(off)
        hipx=HIP[0] if kind=='hind' else SH[0]
        l1=np.linalg.norm(Tp(fe)-P(fe)); l2=np.linalg.norm(Tp(ti)-P(ti)); lf=np.linalg.norm(Tp(fo)-P(fo))
        u=(t-off)%1.0; ystance=GROUND-lf*math.sin(math.radians(phs))
        heel=28.0 if kind=='hind' else 14.0
        ss=lambda z:(lambda q:q*q*(3-2*q))(min(max(z,0.0),1.0))
        if u<BETA:
            x=hipx+xc+L/2-(u/BETA)*L; y=ystance; h=heel*ss((u/BETA-0.55)/0.45); fa=phs+h
        else:
            s=(u-BETA)/(1-BETA); x=hipx+xc-L/2+s*L; y=ystance-lift*math.sin(math.pi*s)**0.8
            h=heel*(1-ss(s/0.35)); fa=phs+h+sw*math.sin(math.pi*s)
        pr=math.radians(phs); hr=math.radians(phs+h)
        x+=lf*(math.cos(pr)-math.cos(hr)); y+=-lf*(math.sin(hr)-math.sin(pr))
        Ap=np.array([x,y]); K,kd=ik(H0,Ap,l1,l2,bend)
        place(fe,H0,kd,cv); place(ti,K,ang(Ap-K),cv); place(fo,Ap,math.radians(fa),cv)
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
    os.makedirs('walk3',exist_ok=True)
    for f in range(80): render(f).save(f'walk3/w{f:03d}.png')
    subprocess.run(['ffmpeg','-v','error','-y','-framerate','24','-i','walk3/w%03d.png','-c:v','libx264','-pix_fmt','yuv420p','-crf','20','walk3.mp4'],check=True)
    sh=Image.new('RGB',(416*4,235*3))
    for kk,f in enumerate(range(0,40,4)):
        im=Image.open(f'walk3/w{f:03d}.png').resize((416,235)); ImageDraw.Draw(im).text((6,6),f'frame {f}',fill=(255,255,0)); sh.paste(im,((kk%4)*416,(kk//4)*235))
    sh.save('walk3_sheet.png'); print('done')
