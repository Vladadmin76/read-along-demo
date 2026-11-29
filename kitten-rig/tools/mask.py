import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
frames=[('lr',9),('lr',12),('lr',16),('rl',3),('rl',5),('rl',9)]
for d,i in frames:
    im=Image.open(f'{d}/f{i:03d}.png').convert('RGB'); a=np.asarray(im)
    lum=a.max(axis=2).astype(float)
    # local background level (dark blue-ish studio): use threshold relative to blurred dark level
    bg=np.percentile(lum,30)
    m=lum>max(75,bg+45)
    m=ndi.binary_opening(m,iterations=1)
    lab,n=ndi.label(ndi.binary_closing(m,iterations=2))
    sizes=ndi.sum(m,lab,range(1,n+1))
    keep=np.isin(lab,[k+1 for k,s in enumerate(sizes) if s>400])
    alpha=np.clip((lum-60)/60,0,1)*ndi.binary_dilation(keep,iterations=2)
    alpha=ndi.gaussian_filter(alpha,0.7)
    rgba=np.dstack([a,(alpha*255).astype(np.uint8)])
    Image.fromarray(rgba,'RGBA').save(f'skel/{d}{i:03d}_full.png')
    print(d,i,'bg',bg,'pixels',int(keep.sum()))
# grid preview for lr9 on blue bg
im=Image.open('skel/lr009_full.png'); bg=Image.new('RGBA',im.size,(40,70,120,255)); bg.alpha_composite(im)
g=ImageDraw.Draw(bg)
for x in range(0,1248,100):
    g.line([(x,0),(x,704)],fill=(255,255,0,255) if x%200==0 else (120,120,0,255),width=1); g.text((x+2,2),str(x),fill=(255,255,0,255))
for y in range(0,704,100):
    g.line([(0,y),(1248,y)],fill=(255,255,0,255) if y%200==0 else (120,120,0,255),width=1); g.text((2,y+2),str(y),fill=(255,255,0,255))
bg.convert('RGB').save('skel/lr009_grid.png')
