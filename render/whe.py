from esc import *
import os
X=(1,0,0);Y=(0,1,0);Z=(0,0,1)
class Whe(Modelo):
    def __init__(s):
        W=np.array([[0,0,1],[-1,0,0],[0,1,0]],float); W[0]*=np.linalg.det(W)
        super().__init__('npcs/personality_sphere/personality_sphere','w',W)
        luz((-60,-90,60),(0,0,0),1.0e5,40,(1,.97,.92)); luz((80,-30,10),(0,0,0),5e4,30,(.6,.8,1)); luz((0,70,50),(0,0,0),6e4,40)
        bpy.context.scene.camera.data.lens=85; mirar(bpy.context.scene.camera,(14,-104,10),(0,0,0))
    def pose(s,izq=0,arr=0,ab=1,ladeo=0):
        """ab: apertura de los párpados, 0-1"""
        R=rot(Y,izq)@rot(Z,arr); d={'eyeball_eye':(R,(0,0,0))}
        for n,g in (('main',31),('compress01',17),('compress02',4)):
            d['eyelid_upper_'+n]=(rot(Z,g*ab),(0,0,0)); d['eyelid_lower_'+n.replace('compress0','compress_0')]=(rot(Z,-g*ab),(0,0,0))
        d['handle_upper']=(rot(Z,8*ab-4),(0,0,0)); d['handle_lower']=(rot(Z,4-8*ab),(0,0,0))
        s.posar(d)
