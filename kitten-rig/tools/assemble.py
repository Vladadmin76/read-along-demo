import numpy as np, json, os
from PIL import Image, ImageDraw, ImageFont
W,H=1248,704
meta=json.load(open('pieces/lr009_meta.json'))
cfg=json.load(open('cfg_lr009.json'))
seg={n:(a,b) for n,a,b,r in cfg['segs']}
seg['head']=((1003,190),(1175,205)); seg['scapula']=((885,325),(810,228))
seg['ribcage']=((790,232),(700,400)); seg['pelvis']=((335,262),(360,205))
def full(name):
    im=Image.open(f'pieces/lr009_{name}.png').convert('RGBA'); c=Image.new('RGBA',(W,H),(0,0,0,0))
    x0,y0,_,_=meta[name]; c.paste(im,(x0,y0)); return c
def sim(img,a,b,a2,b2,scale_len=1.0):
    a,b,a2,b2=[np.array(v,float) for v in (a,b,a2,b2)]
    v1=b-a; v2=b2-a2
    s=np.linalg.norm(v2)/np.linalg.norm(v1)*scale_len
    ang=np.arctan2(v2[1],v2[0])-np.arctan2(v1[1],v1[0])
    R=np.array([[np.cos(ang),-np.sin(ang)],[np.sin(ang),np.cos(ang)]])*s
    Ri=np.linalg.inv(R); t=a-Ri@a2
    return img.transform((W,H),Image.AFFINE,(Ri[0,0],Ri[0,1],t[0],Ri[1,0],Ri[1,1],t[1]),resample=Image.BICUBIC)
def shade(img,k):
    a=np.asarray(img).copy().astype(float); a[...,:3]*=k; return Image.fromarray(a.astype(np.uint8),'RGBA')
# (num, name, source piece, pivot, tip, far?, replace-transform)
def d(a,b,f): 
    a=np.array(a,float); b=np.array(b,float); return tuple(a+(b-a)*f)
paw2=seg['paw_2']; p1=seg['paw_1']
bones=[
 (1,'head','head'),(2,'neck','neck'),(3,'scapula','scapula'),(4,'ribcage','ribcage'),
 (5,'spine_front','spine_front'),(6,'spine_mid','spine_mid'),(7,'spine_rear','spine_rear'),(8,'pelvis','pelvis'),
 (9,'tail_1','tail_1'),(10,'tail_2','tail_2'),(11,'tail_3','tail_3'),(12,'tail_4','tail_4'),(13,'tail_5','tail_5'),
 (14,'hind_near_femur','femur_B'),(15,'hind_near_tibia','tibia_B'),(16,'hind_near_foot','foot_B'),
 (17,'hind_far_femur','femur_A'),(18,'hind_far_tibia','tibia_A'),(19,'hind_far_foot','foot_B'),
 (20,'front_near_humerus','humerus_1'),(21,'front_near_radius','radius_1'),(22,'front_near_paw','paw_2'),
 (23,'front_far_humerus','humerus_1'),(24,'front_far_radius','radius_2'),(25,'front_far_paw','paw_2')]
# destination joints
dst={14:seg['femur_B'],15:seg['tibia_B'],16:seg['foot_B'],17:seg['femur_A'],18:seg['tibia_A'],19:seg['foot_A'],
     20:seg['humerus_1'],21:seg['radius_1'],22:(p1[0],d(p1[0],p1[1],1.0)),
     23:((880,332),(738,420)),24:seg['radius_2'],25:seg['paw_2']}
srcseg={19:seg['foot_B'],22:paw2,23:seg['humerus_1']}
far={17,18,19,23,24,25}
order=[23,24,25,17,18,19, 13,12,11,10,9, 7,6,5,4,8, 2,1,3, 14,15,16,20,21,22]
os.makedirs('canon',exist_ok=True)
imgs={}; rig={}
for num,name,src in bones:
    base=full(src); s_ab=srcseg.get(num, seg.get(src))
    if num in dst:
        a2,b2=dst[num]
        if num in srcseg:
            sa,sb=srcseg[num]
            # replaced piece: map its own axis onto the destination axis (paw slightly longer: 1.0 scale of dest)
            img=sim(base,sa,sb,a2,b2,1.0); pv,tp=a2,b2
        else: img=base; pv,tp=s_ab
    else: img=base; pv,tp=s_ab
    if num in far: img=shade(img,0.62)
    imgs[num]=img
    bb=img.getbbox(); crop=img.crop(bb); crop.save(f'canon/{num:02d}_{name}.png')
    rig[num]={'name':name,'file':f'canon/{num:02d}_{name}.png','bbox':list(bb),'pivot':[round(float(pv[0])-bb[0],1),round(float(pv[1])-bb[1],1)],'tip':[round(float(tp[0])-bb[0],1),round(float(tp[1])-bb[1],1)],'far':num in far}
json.dump(rig,open('canon/rig.json','w'),indent=1)
# render setup pose
canvas=Image.new('RGBA',(W,H),(22,28,44,255))
for n in order: canvas.alpha_composite(imgs[n])
canvas.convert('RGB').save('setup_pose.png')
# numbered version
nb=canvas.copy(); dr=ImageDraw.Draw(nb)
try: fnt=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',17)
except: fnt=None
for n in imgs:
    x0,y0,x1,y1=imgs[n].getbbox(); a=np.asarray(imgs[n])[...,3]; yy,xx=np.where(a>128)
    cx,cy=int(np.median(xx)),int(np.median(yy))
    dr.ellipse([cx-12,cy-12,cx+12,cy+12],fill=(220,30,30,255)); dr.text((cx-(9 if n>9 else 5),cy-9),str(n),fill=(255,255,255,255),font=fnt)
nb.convert('RGB').save('setup_pose_numbered.png')
# side by side with source frame
fr=Image.open('lr/f009.png').convert('RGB'); sb=Image.new('RGB',(W,H*2)); sb.paste(fr,(0,0)); sb.paste(canvas.convert('RGB'),(0,H)); sb.save('compare.png')
print('ok',len(rig))
