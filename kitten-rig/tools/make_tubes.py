"""Simple bone-like tubes for all four legs: 3 parts per leg (upper, lower, paw=hand+toes as ONE piece).
usage: python3 make_tubes.py [paw_axis_px] [hind_upper] [hind_lower]"""
import json, os, sys, glob, numpy as np
from PIL import Image
from scipy import ndimage as ndi
rig=json.load(open('canon/rig.json')); SS=4
def tube(axis_len,half,rk1,rk2,taper_to=None,shade=1.0):
    pad=4; Wd=int(2*max(rk1,rk2,half,(taper_to or 0))+2*pad); Ht=int(axis_len+rk1+rk2+2*pad)
    w,h=Wd*SS,Ht*SS; cx=w/2; y1=(pad+rk1)*SS; y2=(pad+rk1+axis_len)*SS
    yy,xx=np.mgrid[0:h,0:w].astype(float)
    t=np.clip((yy-y1)/(y2-y1),0,1); hw=(half+((taper_to if taper_to else half)-half)*t)*SS
    m=((np.abs(xx-cx)<=hw)&(yy>=y1)&(yy<=y2))|((xx-cx)**2+(yy-y1)**2<=(rk1*SS)**2)|((xx-cx)**2+(yy-y2)**2<=(rk2*SS)**2)
    nx=np.clip((xx-cx)/np.maximum(hw,1),-1,1); b=0.97-0.38*((nx+0.30)/1.3)**2
    for cy,r in ((y1,rk1*SS),(y2,rk2*SS)):
        d=np.sqrt((xx-(cx-0.3*r))**2+(yy-(cy-0.3*r))**2)/(1.35*r); bk=1.0-0.45*d**2
        b=np.where((xx-cx)**2+(yy-cy)**2<=r*r,np.maximum(bk,0.5),b)
    rgb=np.clip(np.array([226,223,208.])[None,None,:]*b[...,None],0,255)
    rgb[m&~ndi.binary_erosion(m,iterations=SS+1)]=np.array([105,103,95.])
    rgb*=shade
    im=Image.fromarray(np.dstack([rgb.astype(np.uint8),(m*255).astype(np.uint8)]),'RGBA').resize((Wd,Ht),Image.LANCZOS)
    return im,(Wd/2,pad+rk1),(Wd/2,pad+rk1+axis_len)
def put(n,nm,im,pv,tp,abs_pivot,far):
    fn=f'canon/{n:02d}_{nm}.png'; im.save(fn)
    bb=[abs_pivot[0]-pv[0],abs_pivot[1]-pv[1],abs_pivot[0]-pv[0]+im.width,abs_pivot[1]-pv[1]+im.height]
    rig[str(n)]={'name':nm,'file':fn,'bbox':[round(v,1) for v in bb],'pivot':[round(pv[0],1),round(pv[1],1)],'tip':[round(tp[0],1),round(tp[1],1)],'far':far}
len_p=float(sys.argv[1]) if len(sys.argv)>1 else 40.0
hu=float(sys.argv[2]) if len(sys.argv)>2 else 190.0
hl=float(sys.argv[3]) if len(sys.argv)>3 else 230.0
k=len_p/84.0
for f in glob.glob('canon/*.png'):
    if int(os.path.basename(f)[:2])>=14: os.remove(f)
for n in range(14,30): rig.pop(str(n),None)
legs=[('front_near',(20,21,22),(895.,330.),181.,189.,11,9,0,False),
      ('front_far', (23,24,25),(895.,330.),181.,189.,11,9,0,True),
      ('hind_near', (14,15,16),(365.,282.),hu,hl,12,10,0,False),
      ('hind_far',  (17,18,19),(365.,282.),hu,hl,12,10,0,True)]
for tag,(a,b,c),piv,L1,L2,h1,h2,_,far in legs:
    sh=0.62 if far else 1.0
    im,pv,tp=tube(L1,h1,h1+6,h2+4,shade=sh); put(a,f'{tag}_upper',im,pv,tp,piv,far)
    p2=(piv[0],piv[1]+L1)
    im,pv,tp=tube(L2,h2,h2+4,12*(0.6+0.4*k),shade=sh); put(b,f'{tag}_lower',im,pv,tp,p2,far)
    p3=(piv[0],piv[1]+L1+L2)
    im,pv,tp=tube(len_p,11*(0.5+0.5*k),12*(0.6+0.4*k),17*(0.6+0.4*k),taper_to=15*(0.55+0.45*k),shade=sh); put(c,f'{tag}_paw',im,pv,tp,p3,far)
json.dump(rig,open('canon/rig.json','w'),indent=1); print('tubes for 4 legs ok; bones:',len(rig))
