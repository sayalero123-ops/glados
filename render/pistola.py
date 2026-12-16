"""La pistola de portales: arte/pistola.png, de lado y apuntando hacia arriba."""
import os
from esc import *

def pistola(ruta, lado=800, ang=38, alza=.12):
    s, cam = preparar(lado, lado, 96)
    m = Modelo('weapons/v_portalgun', 'p', np.eye(3))
    # La textura con la franja azul. Su canal alfa es una máscara de brillo, no transparencia.
    for mat in {ob['mat'] for ob, _ in m.obs} - {'v_portalgun_glass'}:
        n = bpy.data.materials[mat].node_tree
        im = next(x for x in n.nodes if x.type == 'TEX_IMAGE')
        im.image = bpy.data.images.load(os.path.abspath('tex/v_portalgun_blue.png'))
        im.image.alpha_mode = 'CHANNEL_PACKED'
    pts = np.concatenate([np.array([v.co for v in ob.data.vertices]) for ob, _ in m.obs])
    c = Vector((pts.min(0) + pts.max(0)) / 2)
    a = math.radians(ang)
    d, l = Vector((math.cos(a), math.sin(a), alza)), Vector((-math.sin(a), math.cos(a), 0))
    luz(c + d * 60 + l * 45 + Vector((0, 0, 45)), c, 1.1e5, 40, (1, .98, .94))
    luz(c + d * 50 - l * 60, c, 7e4, 50, (.75, .88, 1))
    luz(c - d * 60 + l * 20 + Vector((0, 0, 40)), c, 9e4, 30)
    nucleo = Vector((c.x + 1, c.y, 0))
    for z, e, r in ((21.5, 2200, .6), (14, 1500, .8)):
        p = bpy.data.lights.new('n', 'POINT'); p.energy, p.color, p.shadow_soft_size = e, (.10, .55, 1), r
        o = bpy.data.objects.new('n', p); bpy.context.collection.objects.link(o); o.location = (nucleo.x, nucleo.y, z)
    bpy.ops.mesh.primitive_cylinder_add(radius=.6, depth=8.5, location=(nucleo.x, nucleo.y, 16.5))
    b = bpy.data.materials.new('nucleo'); b.use_nodes = True; q = b.node_tree.nodes['Principled BSDF']
    q.inputs['Base Color'].default_value = (0, .05, .1, 1)
    q.inputs['Emission Color'].default_value = (.03, .42, 1, 1); q.inputs['Emission Strength'].default_value = 3.2
    bpy.context.object.data.materials.append(b)
    cam.data.type = 'ORTHO'; cam.data.ortho_scale = 30
    mirar(cam, c + d * 200, c); render(os.path.abspath(ruta))

if __name__ == '__main__':
    os.makedirs('arte', exist_ok=True); pistola('arte/pistola.png')
