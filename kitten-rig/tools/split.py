import numpy as np, json, sys
from PIL import Image, ImageDraw, ImageFont
def run(frame, cfg, outdir):
    im=Image.open(f'skel/{frame}_full.png'); A=np.asarray(im)
    H,W=A.shape[:2]; alpha=A[...,3]
    ys,xs=np.mgrid[0:H,0:W]; pts=np.c_[xs.ravel(),ys.ravel()]
    solid=alpha>40
    label=np.full((H,W),-1,int); names=[]
    # polygons first (priority)
    for name,poly in cfg['polys']:
        names.append(name)
        pm=Image.new('L',(W,H),0); ImageDraw.Draw(pm).polygon([tuple(p) for p in poly],fill=255); inside=(np.asarray(pm)>0)&solid&(label<0)
        label[inside]=len(names)-1
    # segments: nearest by dist/r
    segs=cfg['segs']; best=np.full((H,W),1e9); bi=np.full((H,W),-1)
    for name,a,b,r in segs:
        names.append(name)
        a=np.array(a,float); b=np.array(b,float); ab=b-a
        t=np.clip(((xs-a[0])*ab[0]+(ys-a[1])*ab[1])/(ab@ab),0,1)
        d=np.hypot(xs-(a[0]+t*ab[0]),ys-(a[1]+t*ab[1]))/r
        upd=d<best; best[upd]=d[upd]; bi[upd]=len(names)-1
    free=(label<0)&solid&(best<=1.0)
    label[free]=bi[free]
    import os; os.makedirs(outdir,exist_ok=True)
    meta={}
    rng=np.random.RandomState(3); cols={}
    prev=np.zeros((H,W,3),np.uint8); prev[:]=(30,40,60)
    for k,name in enumerate(names):
        m=label==k
        if m.sum()<30: continue
        c=tuple(int(v) for v in rng.randint(60,255,3)); cols[name]=c
        prev[m]=c
        from scipy import ndimage as ndi
        mg=ndi.binary_dilation(m,iterations=7)&solid&(label>=0)
        mm=m|mg
        yy,xx=np.where(mm); x0,x1,y0,y1=xx.min(),xx.max()+1,yy.min(),yy.max()+1
        piece=A.copy(); piece[...,3]=np.where(mm,alpha,0)
        Image.fromarray(piece[y0:y1,x0:x1],'RGBA').save(f'{outdir}/{frame}_{name}.png')
        meta[name]=[int(x0),int(y0),int(x1),int(y1)]
        ImageDraw.Draw(Image.fromarray(prev)) 
    pim=Image.fromarray(prev); d=ImageDraw.Draw(pim)
    for name,(x0,y0,x1,y1) in meta.items(): d.text((x0,y0-10),name,fill=(255,255,255))
    left=(solid&(label<0)); pim_a=np.asarray(pim).copy(); pim_a[left]=(255,0,0)
    Image.fromarray(pim_a).save(f'{outdir}/{frame}_check.png')
    json.dump(meta,open(f'{outdir}/{frame}_meta.json','w'))
    print(frame,'pieces',len(meta),'unassigned px',int(left.sum()),'of',int(solid.sum()))
if __name__=='__main__':
    cfg=json.load(open(sys.argv[2])); run(sys.argv[1],cfg,sys.argv[3])
