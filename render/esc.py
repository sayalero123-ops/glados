import bpy,numpy as np,mdl,math
from mathutils import Matrix,Vector
G=np.array([[-1,0,0],[0,0,1],[0,1,0]],float)   # fuente (Y arriba) -> Blender (Z arriba), mirando a -Y
def rot(eje,g):
    return np.array(Matrix.Rotation(math.radians(g),3,Vector(eje)))
class Modelo:
    def __init__(s,ruta,nombre,giro=np.eye(3)):
        s.d=mdl.cargar(ruta); s.G=giro; V=s.d['V']; s.obs=[]
        s.P=V['p'].astype(float); s.N=V['no'].astype(float)
        s.W=V['w'].copy(); s.W[np.arange(3)[None,:]>=V['n'][:,None]]=0; s.W/=s.W.sum(1,keepdims=True)
        s.piv=[np.linalg.inv(h['p2b'])[:3,3] for h in s.d['H']]; s.ix={h['nombre']:i for i,h in enumerate(s.d['H'])}
        for k,(mat,T) in enumerate(s.d['mallas']):
            u,inv=np.unique(T,return_inverse=True); F=inv.reshape(-1,3)[:,::-1]
            me=bpy.data.meshes.new(f'{nombre}{k}'); me.from_pydata(s.P[u]@s.G.T,[],F.tolist()); me.update()
            uv=me.uv_layers.new(); co=V['uv'][u][F.reshape(-1)].copy(); co[:,1]=1-co[:,1]; uv.data.foreach_set('uv',co.ravel())
            me.shade_smooth(); ob=bpy.data.objects.new(me.name,me); bpy.context.collection.objects.link(ob)
            ob['mat']=mat.split('/')[-1].lower(); ob.data.materials.append(material(ob['mat'])); s.obs.append((ob,u))
        s.posar({})
    def posar(s,giros):
        """giros: hueso -> (matriz 3x3 en ejes fuente, desplazamiento) alrededor de su pivote"""
        A=[]
        for i,h in enumerate(s.d['H']):
            D=np.eye(4)
            if h['nombre'] in giros:
                R,t=giros[h['nombre']]; D[:3,:3]=R; D[:3,3]=s.piv[i]-R@s.piv[i]+np.array(t)
            A.append(D if h['padre']<0 else A[h['padre']]@D)
        s.A=A=np.array(A); B=s.d['V']['b']; M=sum(s.W[:,k,None,None]*A[np.minimum(B[:,k],len(A)-1)] for k in range(3))
        P=np.einsum('nij,nj->ni',M[:,:3,:3],s.P)+M[:,:3,3]; N=np.einsum('nij,nj->ni',M[:,:3,:3],s.N)
        N/=np.linalg.norm(N,axis=1,keepdims=True)+1e-9
        for ob,u in s.obs:
            ob.data.vertices.foreach_set('co',(P[u]@s.G.T).ravel()); ob.data.normals_split_custom_set_from_vertices((N[u]@s.G.T).tolist()); ob.data.update()
    def punto(s,p,hueso): return s.G@(s.A[s.ix[hueso]]@np.append(p,1))[:3]
def material(n):
    if n in bpy.data.materials: return bpy.data.materials[n]
    m=bpy.data.materials.new(n); m.use_nodes=True; b=m.node_tree.nodes['Principled BSDF']; L=m.node_tree.links
    import os
    t='tex/'+{'personality_sphere_light_damaged_noblink':'personality_sphere_lights','personality_sphere_light_damaged':'personality_sphere_lights','personality_sphere':'personality_sphere_clean'}.get(n,n)+'.png'
    im=m.node_tree.nodes.new('ShaderNodeTexImage'); im.image=bpy.data.images.load(os.path.abspath(t)); L.new(im.outputs[0],b.inputs['Base Color'])
    b.inputs['Roughness'].default_value=.36; b.inputs['Coat Weight'].default_value=.25; b.inputs['Coat Roughness'].default_value=.2
    if 'selfillum' in n or 'light' in n: L.new(im.outputs[0],b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value=3
    if 'glass' in n: b.inputs['Alpha'].default_value=.12; b.inputs['Roughness'].default_value=.05
    return m
def luz(pos,obj,e,tam,col=(1,1,1)):
    l=bpy.data.lights.new('l','AREA'); l.energy=e; l.size=tam; l.color=col; o=bpy.data.objects.new('l',l); bpy.context.collection.objects.link(o)
    o.location=pos; o.rotation_euler=(Vector(obj)-Vector(pos)).to_track_quat('-Z','Y').to_euler(); return o
def preparar(w,h,muestras=48):
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    s=bpy.context.scene; s.render.engine='CYCLES'; c=s.cycles; c.samples=muestras; c.use_denoising=True
    p=bpy.context.preferences.addons['cycles'].preferences
    for t in ('OPTIX','CUDA'):
        try:
            p.compute_device_type=t; p.get_devices()
            if any(d.type==t for d in p.devices):
                for d in p.devices: d.use=d.type==t
                c.device='GPU'; print('GPU',t); break
        except Exception as e: print(t,e)
    s.render.film_transparent=True; s.render.resolution_x=w; s.render.resolution_y=h; s.render.image_settings.file_format='PNG'; s.render.image_settings.color_mode='RGBA'
    s.view_settings.view_transform='Khronos PBR Neutral'; s.render.use_persistent_data=True
    wd=bpy.data.worlds.new('w'); s.world=wd; wd.use_nodes=True; wd.node_tree.nodes['Background'].inputs[0].default_value=(.5,.6,.75,1); wd.node_tree.nodes['Background'].inputs[1].default_value=.35
    cam=bpy.data.objects.new('c',bpy.data.cameras.new('c')); bpy.context.collection.objects.link(cam); s.camera=cam; cam.data.clip_end=5000
    return s,cam
def mirar(cam,pos,obj): cam.location=pos; cam.rotation_euler=(Vector(obj)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
def render(ruta): bpy.context.scene.render.filepath=ruta; bpy.ops.render.render(write_still=True)
