import numpy as np, json, math, os, subprocess
from PIL import Image, ImageDraw
W,H=1248,704
rig=json.load(open('canon/rig.json'))
IM={int(k):Image.open(v['file']).convert('RGBA') for k,v in rig.items()}
def P(n): b=rig[str(n)]['bbox']; p=rig[str(n)]['pivot']; return np.array([b[0]+p[0],b[1]+p[1]])
def Tp(n): b=rig[str(n)]['bbox']; p=rig[str(n)]['tip']; return np.array([b[0]+p[0],b[1]+p[1]])
def ang(v): return math.atan2(v[1],v[0])
def place(n,J,theta_world,canvas):
    """put bone n with pivot at J, bone axis pointing at world angle theta_world (rad, y down)"""
    th=theta_world-ang(Tp(n)-P(n)); c,s=math.cos(th),math.sin(th)
    b=rig[str(n)]['bbox']; px,py=rig[str(n)]['pivot']
    # output(x',y') -> crop coords
    a_,b_,c_=c,s,px-(c*J[0]+s*J[1]); d_,e_,f_=-s,c,py-(-s*J[0]+c*J[1])
    layer=IM[n].transform((W,H),Image.AFFINE,(a_,b_,c_,d_,e_,f_),resample=Image.BICUBIC)
    canvas.alpha_composite(layer)
GROUND=692.0; N=40; BETA=0.60; L=300.0
def bodyT(t):
    bob=5*math.sin(2*math.pi*2*t+0.6); th=math.radians(1.0)*math.sin(2*math.pi*2*t+2.2)
    return bob,th
C0=np.array([600.,250.])
def Tb(p,bob,th):
    v=p-C0; c,s=math.cos(th),math.sin(th); return C0+np.array([c*v[0]-s*v[1],s*v[0]+c*v[1]])+np.array([0,bob])
legs={ # name:(femur,tibia,foot, hip_num_for_pos, bend, stance_angle_deg, swing_extra_deg, xc_offset, phase_off, lift)
 'FR':(20,21,22,'front',+1,28,28,-30,0.00,46),
 'HL':(17,18,19,'hind',-1,55,30,40,0.25,52),
 'FL':(23,24,25,'front',+1,28,28,-30,0.50,46),
 'HR':(14,15,16,'hind',-1,55,30,40,0.75,52)}
hip_pos={'hind':P(14),'front':P(20)}
def ik(Hp,Pt,l1,l2,bend):
    v=Pt-Hp; d=np.linalg.norm(v); d=min(max(d,abs(l1-l2)+2),l1+l2-2)
    a=ang(v); phi=math.acos((l1*l1+d*d-l2*l2)/(2*l1*d))
    kd=a+bend*phi; K=Hp+l1*np.array([math.cos(kd),math.sin(kd)])
    return K,kd
def render(f):
    t=(f%N)/N; bob,th=bodyT(t)
    cv=Image.new('RGBA',(W,H),(22,28,44,255)); d=ImageDraw.Draw(cv)
    v=L/(BETA*N)  # px per frame ground speed
    d.line([(0,698),(W,698)],fill=(90,100,120,255),width=2)
    for k in range(-1,18):
        x=(k*80-(f*v))%(W+80)-40; d.line([(x,692),(x,704)],fill=(120,130,150,255),width=2)
    def body(n,extra=0.0):
        J=Tb(P(n),bob,th); place(n,J,ang(Tp(n)-P(n))+th+extra,cv)
    # far legs first
    def leg(name):
        fe,ti,fo,kind,bend,phs,sw,xc,off,lift=legs[name]
        H0=Tb(hip_pos[kind],bob,th)
        l1=np.linalg.norm(Tp(fe)-P(fe)); l2=np.linalg.norm(Tp(ti)-P(ti)); lf=np.linalg.norm(Tp(fo)-P(fo))
        u=(t-off)%1.0
        ystance=GROUND-lf*math.sin(math.radians(phs))
        if u<BETA:
            x=hip_pos[kind][0]+xc+L/2-(u/BETA)*L; y=ystance; fa=phs
        else:
            s=(u-BETA)/(1-BETA); x=hip_pos[kind][0]+xc-L/2+s*L; y=ystance-lift*math.sin(math.pi*s)**0.8; fa=phs+sw*math.sin(math.pi*s)
        A=np.array([x,y]); K,kd=ik(H0,A,l1,l2,bend)
        place(fe,H0,kd,cv); place(ti,K,ang(A-K),cv); place(fo,A,math.radians(fa),cv)
    leg('FL'); leg('HL')
    # tail chain
    J=Tb(P(9),bob,th)
    for i,n in enumerate([9,10,11,12,13]):
        sway=math.radians(7)*math.sin(2*math.pi*t-0.7*i)
        a=ang(Tp(n)-P(n))+th+sway; place(n,J,a,cv); J=J+np.linalg.norm(Tp(n)-P(n))*np.array([math.cos(a),math.sin(a)])
    for n in [7,6,5,4,8,2,1,3]: body(n)
    leg('FR'); leg('HR')
    return cv.convert('RGB')
if __name__=='__main__':
    os.makedirs('walk',exist_ok=True)
    for f in range(80): render(f).save(f'walk/w{f:03d}.png')
    subprocess.run(['ffmpeg','-v','error','-y','-framerate','24','-i','walk/w%03d.png','-c:v','libx264','-pix_fmt','yuv420p','-crf','20','walk.mp4'],check=True)
    sh=Image.new('RGB',(416*4,235*3))
    for k,f in enumerate(range(0,40,4)):
        im=Image.open(f'walk/w{f:03d}.png').resize((416,235)); ImageDraw.Draw(im).text((6,6),f'frame {f}',fill=(255,255,0)); sh.paste(im,((k%4)*416,(k//4)*235))
    sh.save('walk_sheet.png'); print('done')
