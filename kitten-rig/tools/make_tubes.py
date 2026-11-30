import json, numpy as np
from PIL import Image
from scipy import ndimage as ndi
rig=json.load(open('canon/rig.json'))
SS=4
def tube(axis_len,half,rk1,rk2,taper_to=None,name=''):
    """vertical bone-like tube: top knob circle (r=rk1) centre=pivot, bottom knob circle (r=rk2) centre=tip.
       half = shaft half-width at top; taper_to = shaft half-width at bottom (for the paw)."""
    pad=4; Wd=int(2*max(rk1,rk2,half,(taper_to or 0))+2*pad); Ht=int(axis_len+rk1+rk2+2*pad)
    w,h=Wd*SS,Ht*SS; cx=w/2; y1=(pad+rk1)*SS; y2=(pad+rk1+axis_len)*SS
    yy,xx=np.mgrid[0:h,0:w].astype(float)
    t=np.clip((yy-y1)/(y2-y1),0,1); hw=(half+((taper_to if taper_to else half)-half)*t)*SS
    shaft=(np.abs(xx-cx)<=hw)&(yy>=y1)&(yy<=y2)
    c1=(xx-cx)**2+(yy-y1)**2<=(rk1*SS)**2; c2=(xx-cx)**2+(yy-y2)**2<=(rk2*SS)**2
    m=shaft|c1|c2
    # shading: cylinder across shaft, sphere on knobs; light from upper-left
    nx=np.clip((xx-cx)/np.maximum(hw,1),-1,1)
    b=0.97-0.38*((nx+0.30)/1.3)**2
    for cy,r in ((y1,rk1*SS),(y2,rk2*SS)):
        d=np.sqrt((xx-(cx-0.3*r))**2+(yy-(cy-0.3*r))**2)/(1.35*r)
        bk=1.0-0.45*d**2; inside=(xx-cx)**2+(yy-cy)**2<=r*r; b=np.where(inside,np.maximum(bk,0.5),b)
    base=np.array([226,223,208.]); rgb=np.clip(base[None,None,:]*b[...,None],0,255)
    er=ndi.binary_erosion(m,iterations=2*SS//2+1); edge=m&~er
    rgb[edge]=np.array([105,103,95.])
    a=(m*255).astype(np.uint8); img=np.dstack([rgb.astype(np.uint8),a])
    im=Image.fromarray(img,'RGBA').resize((Wd,Ht),Image.LANCZOS)
    return im,(Wd/2,pad+rk1),(Wd/2,pad+rk1+axis_len)
def put(n,nm,im,pv,tp,abs_pivot):
    fn=f'canon/{n:02d}_{nm}.png'; im.save(fn)
    bb=[abs_pivot[0]-pv[0],abs_pivot[1]-pv[1],abs_pivot[0]-pv[0]+im.width,abs_pivot[1]-pv[1]+im.height]
    rig[str(n)]={'name':nm,'file':fn,'bbox':[round(v,1) for v in bb],'pivot':[round(pv[0],1),round(pv[1],1)],'tip':[round(tp[0],1),round(tp[1],1)],'far':False}
import os
SH=(895.0,330.0)
len_h=181.0; len_f=189.0; import sys
len_p=float(sys.argv[1]) if len(sys.argv)>1 else 84.0
h,pv,tp=tube(len_h,11,17,14); put(20,'front_near_humerus',h,pv,tp,SH)
Pb=(815.0,495.0); f,pv,tp=tube(len_f,9,13,12); put(21,'front_near_radius',f,pv,tp,Pb)
Wr=(915.0,655.0); k=len_p/84.0
p,pv,tp=tube(len_p,11*(0.5+0.5*k),12*(0.6+0.4*k),17*(0.6+0.4*k),taper_to=15*(0.55+0.45*k)); put(22,'front_near_paw',p,pv,tp,Wr)
# drop the near-front toes bone
for k in ('28',):
    if k in rig: 
        if os.path.exists(rig[k]['file']): os.remove(rig[k]['file'])
        del rig[k]
for old in ('canon/20_front_near_humerus.png','canon/21_front_near_radius.png','canon/22_front_near_foot.png'):
    pass
if os.path.exists('canon/22_front_near_foot.png'): os.remove('canon/22_front_near_foot.png')
json.dump(rig,open('canon/rig.json','w'),indent=1)
# preview
sheet=Image.new('RGB',(480,330),(40,70,120)); x=10
for im in (h,f,p):
    sheet.paste(im,(x,10),im); x+=im.width+40
sheet.save('tubes_preview.png'); print('tubes ok')
