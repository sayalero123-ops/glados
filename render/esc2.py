from esc import *
import os
X=(1,0,0);Y=(0,1,0);Z=(0,0,1)
U=np.array([0,-37,-11.8]); U/=np.linalg.norm(U)
def emisor(nombre,col,f):
    m=bpy.data.materials.new(nombre); m.use_nodes=True; n=m.node_tree; n.nodes.clear(); e=n.nodes.new('ShaderNodeEmission'); o=n.nodes.new('ShaderNodeOutputMaterial')
    # centro casi blanco, borde ámbar
    t=n.nodes.new('ShaderNodeTexCoord'); g=n.nodes.new('ShaderNodeVectorMath'); g.operation='LENGTH'; r=n.nodes.new('ShaderNodeValToRGB')
    n.links.new(t.outputs['Object'],g.inputs[0]); n.links.new(g.outputs['Value'],r.inputs[0]); n.links.new(r.outputs[0],e.inputs[0]); n.links.new(e.outputs[0],o.inputs[0])
    c=r.color_ramp; c.elements[0].color=col[0]; c.elements[0].position=.0; c.elements[1].color=col[2]; c.elements[1].position=1; k=c.elements.new(.5); k.color=col[1]
    e.inputs[1].default_value=f; return m
class Glados(Modelo):
    def __init__(s):
        super().__init__('npcs/glados/glados_animation','g',G)
        bpy.ops.mesh.primitive_circle_add(vertices=48,radius=1,fill_type='NGON'); s.ojo=bpy.context.object
        s.ojo.data.materials.append(emisor('ojo',[(1,.86,.32,1),(1,.55,.03,1),(.8,.22,.0,1)],1.25))
        l=bpy.data.lights.new('ojo','SPOT'); l.energy=9e4; l.color=(1,.55,.1); l.spot_size=2.6; l.shadow_soft_size=3; s.foco=bpy.data.objects.new('ojo',l); bpy.context.collection.objects.link(s.foco)
        s.quitar_banda()
    def quitar_banda(s):
        """Quita la banda horizontal de la frente y sus enganches: queda tosca."""
        import bmesh
        s.pose(19,0)
        for ob,u in s.obs:
            if ob['mat']!='glados_head': continue
            me=ob.data; P=np.empty(len(me.vertices)*3); me.vertices.foreach_get('co',P); P=P.reshape(-1,3)
            F=np.array([p.vertices[:] for p in me.polygons]); _,w=np.unique(s.P[u].round(3),axis=0,return_inverse=True); w=w.ravel(); E=w[F]; lab=np.arange(w.max()+1)
            while True:  # piezas sueltas: cada vértice toma el menor número de sus vecinos
                b=lab.copy(); k=lab[E].min(1)
                for q in range(3): np.minimum.at(b,E[:,q],k)
                b=b[b]
                if (b==lab).all(): break
                lab=b
            L=lab[w]; FL=L[F[:,0]]; fuera=[]
            for k in np.unique(L):
                q=P[L==k]; lo,hi=q.min(0),q.max(0)
                banda=hi[0]-lo[0]>30 and hi[2]-lo[2]<12 and -364<lo[2] and hi[2]<-349 and lo[1]<-80
                enganche=-366<lo[2] and hi[2]<-346 and hi[1]<-56 and (hi[0]<0 or lo[0]>28)
                if banda or enganche: fuera.append(k); print('fuera',k,lo.round(1),hi.round(1))
            bm=bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
            bmesh.ops.delete(bm,geom=[bm.faces[i] for i in np.where(np.isin(FL,fuera))[0]],context='FACES_ONLY'); bm.to_mesh(me); bm.free()
    def pose(s,yaw,pitch,cierre=0,cara=58):
        e='glados_export_'
        s.posar({e+'neck_baseZ':(rot(Y,yaw*.45),(0,0,0)),e+'head_tip':(rot(Y,yaw*.55)@rot(X,pitch*.3),(0,0,0)),
                 e+'head_rotate_outer':(rot(X,cara+pitch*.7),(0,0,0)),e+'head_rotate_inner':(rot(X,cara+pitch*.7),(0,0,0)),
                 e+'headbits_eye_flap01':(rot(X,s.f1*cierre),(0,0,0)),e+'headbits_eye_flap02':(rot(X,s.f2*cierre),(0,0,0))})
        h=e+'headbits_eye_leftright'; c=np.array([3.2,-405,-51.8])
        a=s.punto(c+U*s.prof,h); b=s.punto(c+U*(s.prof+10),h); d=Vector(b-a).normalized()
        s.ojo.location=a; s.ojo.rotation_euler=d.to_track_quat('Z','Y').to_euler(); s.ojo.scale=(s.radio,)*3
        s.foco.data.energy=9e4*max(0,1-1.3*cierre)
        s.foco.location=Vector(a)+d*3; s.foco.rotation_euler=d.to_track_quat('-Z','Y').to_euler(); return Vector(a),d
    f1=9; f2=-9; prof=7; radio=4.3
def luces():
    luz((-260,-380,-120),(0,0,-330),2.4e6,160,(1,.97,.92)); luz((330,-120,-200),(0,0,-330),1.5e6,120,(.55,.78,1)); luz((0,260,-100),(0,0,-300),2.2e6,150,(.7,.85,1)); luz((0,-250,-600),(0,0,-350),3e5,200,(1,.8,.5))
