import json, numpy as np
from PIL import Image, ImageDraw
W,H=1248,704
meta=json.load(open('pieces/lr009_meta.json')); rig=json.load(open('canon/rig.json'))
def crop_of(name):
    im=Image.open(f'pieces/lr009_{name}.png').convert('RGBA'); c=Image.new('RGBA',(W,H),(0,0,0,0)); c.paste(im,tuple(meta[name][:2]))
    bb=c.getbbox(); return c.crop(bb),bb
def shade(img,k):
    a=np.asarray(img).copy().astype(float); a[...,:3]*=k; return Image.fromarray(a.astype(np.uint8),'RGBA')
def scale(img,pv,J,tp,s):
    if s==1: return img,pv,J,tp
    im=img.resize((max(1,round(img.width*s)),max(1,round(img.height*s))),Image.LANCZOS)
    f=lambda p:(p[0]*s,p[1]*s); return im,f(pv),f(J),f(tp)
def split(img,pv,J,tp,ov=6):
    a=np.asarray(img).copy(); h,w=a.shape[:2]
    ax=np.array(J,float)-np.array(pv,float); ax/=np.linalg.norm(ax)
    ys,xs=np.mgrid[0:h,0:w]; dd=(xs-J[0])*ax[0]+(ys-J[1])*ax[1]
    def cut(mask,pvt,tpt):
        b=a.copy(); b[...,3]=np.where(mask,a[...,3],0); im=Image.fromarray(b,'RGBA'); bb=im.getbbox(); im=im.crop(bb)
        return im,[pvt[0]-bb[0],pvt[1]-bb[1]],[tpt[0]-bb[0],tpt[1]-bb[1]]
    foot=cut(dd<=ov,pv,J); toes=cut(dd>=-ov,J,tp); return foot,toes
# sources: (name, J in crop coords, pivot, tip) -- from canon crops of 16 and 25
srcs={}
imgB,bbB=crop_of('foot_B'); pvB=rig['16']['pivot']; tpB=rig['16']['tip']; JB=(117,78)
img2,bb2=crop_of('paw_2'); pv2=rig['25']['pivot']; tp2=rig['25']['tip']; J2=(22,62)
jobs=[(16,26,imgB,pvB,JB,tpB,1.0,1.0,'hind_near'),
      (19,27,shade(imgB,0.62),pvB,JB,tpB,130/np.linalg.norm(np.array(tpB)-np.array(pvB)),1.0,'hind_far'),
      (22,28,img2,pv2,J2,tp2,1.25,1.0,'front_near'),
      (25,29,shade(img2,0.62),pv2,J2,tp2,1.0,1.0,'front_far')]
out={}
for nf,nt,img,pv,J,tp,s,_,tag in jobs:
    im,pv_,J_,tp_=scale(img,pv,J,tp,s)
    (fi,fp,ft),(ti,tpv,tt)=split(im,pv_,J_,tp_)
    for n,imx,p,t,nm in [(nf,fi,fp,ft,'foot'),(nt,ti,tpv,tt,'toes')]:
        fn=f'canon/{n:02d}_{tag}_{nm}.png'; imx.save(fn)
        rig[str(n)]={'name':f'{tag}_{nm}','file':fn,'bbox':[0,0,imx.width,imx.height],'pivot':[round(float(p[0]),1),round(float(p[1]),1)],'tip':[round(float(t[0]),1),round(float(t[1]),1)],'far':'far' in tag}
        out[n]=imx
json.dump(rig,open('canon/rig.json','w'),indent=1)
# remove old files for 16,19,22,25 if names differ
import os
for n,old in [(16,'16_hind_near_foot.png'),(19,'19_hind_far_foot.png'),(22,'22_front_near_paw.png'),(25,'25_front_far_paw.png')]:
    p=f'canon/{old}'
    if os.path.exists(p) and rig[str(n)]['file']!=p: os.remove(p)
# sheet
nums=[16,26,19,27,22,28,25,29]; CW,CH=330,290; sheet=Image.new('RGB',(CW*4,CH*2),(40,70,120)); d=ImageDraw.Draw(sheet)
for k,n in enumerate(nums):
    im=out[n]; sc=min((CW-20)/im.width,(CH-40)/im.height,3.0); big=im.resize((int(im.width*sc),int(im.height*sc)),Image.LANCZOS)
    x=(k%4)*CW; y=(k//4)*CH; sheet.paste(big,(x+10,y+30),big)
    r=rig[str(n)]; d.text((x+8,y+6),f"{n} {r['name']}",fill=(255,255,120))
    px,py=r['pivot']; tx,ty=r['tip']
    d.ellipse([x+10+px*sc-5,y+30+py*sc-5,x+10+px*sc+5,y+30+py*sc+5],fill=(255,0,0)); d.ellipse([x+10+tx*sc-5,y+30+ty*sc-5,x+10+tx*sc+5,y+30+ty*sc+5],fill=(0,255,0))
sheet.save('feet_split_sheet.png'); print('ok')
