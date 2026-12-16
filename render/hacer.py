"""Renderiza las imágenes de GLaDOS y Wheatley en arte/ (PNG) y anota dónde cae el ojo en cada una."""
import sys,json,time; sys.path.insert(0,__file__.rsplit('/',1)[0])
from esc2 import *
from bpy_extras.object_utils import world_to_camera_view as wcv
os.makedirs('arte',exist_ok=True); W,H,K=384,330,2
YAW=[-6+50*i/24 for i in range(25)]; PIT=[-14+28*i/6 for i in range(7)]
s,cam=preparar(W*K,H*K,64); m=Glados(); m.f1,m.f2=4,-4; luces(); cam.data.lens=70
r=math.radians(30); c=Vector((6-11*math.cos(r),-6-11*math.sin(r),-350)); mirar(cam,c+Vector((math.sin(r)*345,-math.cos(r)*345,-25)),c)
info={'yaw':len(YAW),'pitch':len(PIT),'escala':K,'ancho':W,'alto':H,'ojos':[]}; t=time.time()
for i,y in enumerate(YAW):
    for j,p in enumerate(PIT):
        a,d=m.pose(y,p); bpy.context.view_layer.update(); q=wcv(s,cam,a); s.render.use_border=False
        render(os.path.abspath(f'arte/g_{i}_{j}.png'))
        ex,ey=q.x*W*K,(1-q.y)*H*K; n=52; x0,y0=int(ex)-n,int(ey)-n
        s.render.use_border=s.render.use_crop_to_border=True
        s.render.border_min_x=x0/(W*K); s.render.border_max_x=(x0+2*n)/(W*K); s.render.border_min_y=1-(y0+2*n)/(H*K); s.render.border_max_y=1-y0/(H*K)
        m.pose(y,p,1); m.ojo.scale=(1e-4,)*3; render(os.path.abspath(f'arte/c_{i}_{j}.png'))
        frente=max(0,d.dot((cam.location-a).normalized())); info['ojos'].append([round(ex/K,1),round(ey/K,1),round(frente,2),x0,y0])
    print('yaw',i,round(time.time()-t),'s',flush=True)
s.render.use_border=False; s.render.resolution_x=s.render.resolution_y=512; cam.data.lens=100
c=Vector((-10,-52,-362)); mirar(cam,c+Vector((math.sin(r)*300,-math.cos(r)*300,-15)),c); m.pose(14,2); render(os.path.abspath('arte/icono.png'))
from whe import Whe
s,cam=preparar(168,168,64); w=Whe()
for i in range(5):
    for j in range(3):
        for ab,n in ((1,'w'),(0,'wc')): w.pose((i-2)*9,(j-1)*8,ab); render(os.path.abspath(f'arte/{n}_{i}_{j}.png'))
w.pose(0,-6,.3); render(os.path.abspath('arte/wd.png'))
json.dump(info,open('arte/info.json','w')); print('FIN',round(time.time()-t))
