"""Pasa arte/*.png a webp y lo instala en ~/.local/share/glados/arte.

El modelo está hueco: entre el ojo y la carcasa se veía el escritorio. Esas rendijas (zonas
transparentes cerradas, cerca del ojo) se rellenan de oscuro.
"""
import glob,json,shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFilter
D=Path.home()/'.local/share/glados/arte'; D.mkdir(parents=True,exist_ok=True)
info=json.load(open('arte/info.json')); K=info['escala']; CERCA=75*K
OSCURO=Image.new('RGBA',(1,1),(9,11,13,255))
def huecos(im,ex,ey):
    """Máscara de las zonas transparentes que no tocan el exterior y están junto al ojo."""
    a=np.array(im.getchannel('A'))<250
    b=Image.fromarray(np.pad(a,1,constant_values=True).astype('uint8')*255).copy()  # copia: la original es de solo lectura
    ImageDraw.floodfill(b,(0,0),128)                       # el exterior
    assert b.getpixel((0,0))==128
    b=np.array(b)[1:-1,1:-1]==255
    y,x=np.ogrid[:a.shape[0],:a.shape[1]]; b&=(x-ex)**2+(y-ey)**2<CERCA**2
    return Image.fromarray(b.astype('uint8')*255).filter(ImageFilter.MaxFilter(5))
def rellenar(im,m):
    return Image.composite(Image.alpha_composite(OSCURO.resize(im.size),im),im,m)
def guardar(im,n): im.save(D/(n+'.webp'),quality=88,method=4)
def postura(ij):
    i,j=ij; ex,ey,_,x0,y0=info['ojos'][i*info['pitch']+j]
    g=Image.open(f'arte/g_{i}_{j}.png').convert('RGBA'); c=Image.open(f'arte/c_{i}_{j}.png').convert('RGBA')
    m=huecos(g,ex*K,ey*K); guardar(rellenar(g,m),f'g_{i}_{j}'); guardar(rellenar(c,m.crop((x0,y0,x0+c.width,y0+c.height))),f'c_{i}_{j}')
    return np.count_nonzero(np.array(m))
with ThreadPoolExecutor() as e:
    n=list(e.map(postura,[(i,j) for i in range(info['yaw']) for j in range(info['pitch'])]))
for r in glob.glob('arte/w*.png'): guardar(Image.open(r),Path(r).stem)
shutil.copy('arte/info.json',D); shutil.copy('arte/icono.png',Path(__file__).resolve().parent.parent/'icono.png')
print(len(list(D.iterdir())),'archivos; píxeles rellenados por postura:',min(n),'-',max(n))
